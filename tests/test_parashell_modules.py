from __future__ import annotations

import ast
import base64
import importlib
import importlib.machinery
import json
import sys
from pathlib import Path

import pytest

from parashell_test_support import BRIDGE_DIR, MODULE_SOURCE, load_module_from_path

# Extension suffixes as reported by CPython 3.11 on each target platform. The CI
# assembles all three platforms' tagged binaries into one addon folder, so at
# runtime every platform sees the other two platforms' extensions alongside its
# own. The discovery loop must derive one clean, importable stem per module and
# ignore foreign-platform binaries.
_PLATFORM_EXTENSION_SUFFIXES = {
    "linux": [".cpython-311-x86_64-linux-gnu.so", ".abi3.so", ".so"],
    "macos": [".cpython-311-darwin.so", ".abi3.so", ".so"],
    "windows": [".cp311-win_amd64.pyd", ".pyd"],
}

SOURCE_FILES = sorted(MODULE_SOURCE.rglob("*.py"))
MODULE_DIRS = {"agent", "auth", "bridge"}
PNG_1X1 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/"
    "p9sAAAAASUVORK5CYII="
)


def test_all_parashell_source_files_are_discovered() -> None:
    assert SOURCE_FILES, "modules/src must contain Python modules"
    discovered_roots = {
        path.relative_to(MODULE_SOURCE).parts[0] for path in SOURCE_FILES
    }
    assert discovered_roots == MODULE_DIRS


@pytest.mark.parametrize(
    "source_file", SOURCE_FILES, ids=lambda path: str(path.relative_to(MODULE_SOURCE))
)
def test_all_parashell_source_files_compile(source_file: Path) -> None:
    source = source_file.read_text(encoding="utf-8")
    compile(source, str(source_file), "exec")


@pytest.mark.parametrize("platform", sorted(_PLATFORM_EXTENSION_SUFFIXES))
def test_module_discovery_ignores_foreign_platform_binaries(
    platform: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Discovery must yield one clean stem per module on every OS.

    Regression guard: the CI ships Linux (.so), macOS (.so), and Windows (.pyd)
    binaries in the same synced addon folder. Discovery delegates to
    ``pkgutil.iter_modules``, which resolves modules through CPython's own import
    machinery and only reports files whose suffix is importable by the running
    interpreter, so tagged foreign-platform binaries (``*-darwin.so`` on Linux,
    ``*.pyd`` on POSIX, ``*.so`` on Windows) are skipped and every reported name
    is a bare, importable top-level module name.
    """
    sys.path.insert(0, str(BRIDGE_DIR))
    sys.modules.pop("bridge", None)
    bridge = importlib.import_module("bridge")

    monkeypatch.setattr(
        importlib.machinery,
        "EXTENSION_SUFFIXES",
        list(_PLATFORM_EXTENSION_SUFFIXES[platform]),
    )

    # Two compiled modules, each present as all three platforms' tagged binaries,
    # plus a plain-Python skip-compiled helper and ignorable dunder/pycache noise.
    for stem in ("rpc_ping", "rpc_get_object"):
        (tmp_path / f"{stem}.cpython-311-x86_64-linux-gnu.so").touch()
        (tmp_path / f"{stem}.cpython-311-darwin.so").touch()
        (tmp_path / f"{stem}.cp311-win_amd64.pyd").touch()
    (tmp_path / "acs.py").touch()
    (tmp_path / "__init__.cpython-311-x86_64-linux-gnu.so").touch()
    (tmp_path / "rpc_ping.cpython-311-x86_64-linux-gnu.so.pyc").touch()

    discovered = bridge._discover_importable_modules(str(tmp_path))

    assert discovered == ["acs", "rpc_get_object", "rpc_ping"]
    # Every stem must be a bare, importable top-level module name (no dotted
    # foreign-platform tags leaking through).
    assert all("." not in name for name in discovered)
    assert not any(name.startswith("_") for name in discovered)


def test_module_loader_skips_unloadable_foreign_binary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A foreign bare-'.so' must not abort the loader.

    On POSIX ``EXTENSION_SUFFIXES`` ends with a bare ``.so``, so a foreign build
    that ships as ``other_platform.so`` (e.g. a musl or other-arch binary) is
    reported by ``pkgutil.iter_modules`` yet fails to import. The loader must
    catch that ImportError, skip the module, and still register every native
    module instead of aborting the whole bridge.

    The failing import's ``exc.name`` equals the module being loaded (the
    extension file itself is what cannot load), which is how the loader tells a
    foreign binary apart from a native module with a broken internal dependency.
    """
    sys.path.insert(0, str(BRIDGE_DIR))
    sys.modules.pop("bridge", None)
    bridge = importlib.import_module("bridge")

    tools_dir = tmp_path / "tools"
    tools_dir.mkdir()
    # One genuinely importable native tool module...
    (tools_dir / "native_tool.py").write_text("loaded = True\n", encoding="utf-8")
    # ...and a foreign bare-'.so' that discovery reports but import rejects.
    (tools_dir / "foreign_tool.so").write_bytes(b"not a real ELF shared object")

    monkeypatch.setattr(bridge, "_TOOLS_DIR", str(tools_dir))
    monkeypatch.setattr(bridge, "_tools_loaded", False)
    monkeypatch.syspath_prepend(str(tools_dir))
    for stem in ("native_tool", "foreign_tool"):
        sys.modules.pop(stem, None)

    bridge._load_tools()

    assert bridge._tools_loaded is True
    assert "native_tool" in sys.modules
    assert "foreign_tool" not in sys.modules


def test_module_loader_propagates_broken_native_dependency(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A native module with a broken internal import must NOT be hidden.

    Regression guard for the foreign-binary skip path: it must only swallow the
    ImportError raised when the discovered module itself cannot load (a foreign
    or otherwise unloadable extension, whose ``exc.name`` is the module name or
    ``None``). A native ``.py`` tool whose own body imports a missing dependency
    raises ``ModuleNotFoundError`` naming that *other* module, and silently
    skipping it would let a genuinely broken tool vanish while the bridge starts
    'successfully'. The loader must let that error propagate.
    """
    sys.path.insert(0, str(BRIDGE_DIR))
    sys.modules.pop("bridge", None)
    bridge = importlib.import_module("bridge")

    tools_dir = tmp_path / "tools"
    tools_dir.mkdir()
    # A native tool whose own import line references a dependency that is absent.
    (tools_dir / "broken_tool.py").write_text(
        "import a_dependency_that_does_not_exist_xyz\n", encoding="utf-8"
    )

    monkeypatch.setattr(bridge, "_TOOLS_DIR", str(tools_dir))
    monkeypatch.setattr(bridge, "_tools_loaded", False)
    monkeypatch.syspath_prepend(str(tools_dir))
    sys.modules.pop("broken_tool", None)

    with pytest.raises(ModuleNotFoundError) as excinfo:
        bridge._load_tools()

    assert excinfo.value.name == "a_dependency_that_does_not_exist_xyz"
    assert bridge._tools_loaded is False


def test_is_foreign_binary_import_error_discriminates_by_name() -> None:
    """The discriminator skips only self-failures, never a named missing dep."""
    sys.path.insert(0, str(BRIDGE_DIR))
    sys.modules.pop("bridge", None)
    bridge = importlib.import_module("bridge")

    # Foreign/unloadable extension: the module we asked for is the one that
    # failed, so exc.name matches (or is None when the loader supplies no name).
    self_failure = ImportError("wrong ELF class", name="rpc_ping")
    assert bridge._is_foreign_binary_import_error(self_failure, "rpc_ping") is True
    nameless_failure = ImportError("file too short")
    assert bridge._is_foreign_binary_import_error(nameless_failure, "rpc_ping") is True

    # Broken internal dependency: a different module is missing -> never skip.
    dep_failure = ModuleNotFoundError("No module named 'numpy'", name="numpy")
    assert bridge._is_foreign_binary_import_error(dep_failure, "rpc_ping") is False


def test_bridge_helper_responses_are_strict_json_and_text() -> None:
    sys.path.insert(0, str(BRIDGE_DIR))
    sys.modules.pop("bridge", None)
    bridge = importlib.import_module("bridge")

    text = bridge.text_response("hello")
    assert len(text) == 1
    assert text[0].type == "text"
    assert text[0].text == "hello"

    payload = {"ok": True, "items": [1, "two"]}
    response = bridge.json_response(payload)
    assert response[0].type == "text"
    assert json.loads(response[0].text) == payload


def test_bridge_png_validation_and_image_fallbacks() -> None:
    sys.path.insert(0, str(BRIDGE_DIR))
    sys.modules.pop("bridge", None)
    bridge = importlib.import_module("bridge")

    assert bridge._is_valid_png_b64(PNG_1X1) is True
    assert bridge._is_valid_png_b64("") is False
    assert (
        bridge._is_valid_png_b64(base64.b64encode(b"not a png").decode("ascii"))
        is False
    )

    image_response = bridge.image_content_or_text(PNG_1X1, "fallback")
    assert image_response[0].type == "image"
    assert image_response[0].mimeType == "image/png"

    fallback_response = bridge.image_content_or_text("invalid", "fallback")
    assert fallback_response[0].type == "text"
    assert fallback_response[0].text == "fallback"


def test_bridge_autosave_summary_covers_success_failure_and_empty_states() -> None:
    sys.path.insert(0, str(BRIDGE_DIR))
    sys.modules.pop("bridge", None)
    bridge = importlib.import_module("bridge")

    assert (
        bridge._format_autosave_summary({"success": False, "error": "disk full"})
        == "Autosave error: disk full"
    )
    assert (
        bridge._format_autosave_summary({"success": True, "results": []})
        == "Autosave: no open documents."
    )
    summary = bridge._format_autosave_summary(
        {
            "success": True,
            "results": [
                {"name": "SavedDoc", "saved": True, "path": "/tmp/saved.FCStd"},
                {"name": "SkippedDoc", "saved": False, "reason": "untitled"},
            ],
        }
    )
    assert "1 saved, 1 skipped" in summary
    assert "SavedDoc -> /tmp/saved.FCStd" in summary
    assert "SkippedDoc skipped: untitled" in summary


def test_auth_core_pkce_state_and_jwt_helpers() -> None:
    auth_core = load_module_from_path(
        "auth_core_under_test", MODULE_SOURCE / "auth" / "auth_core.py"
    )

    verifier, challenge = auth_core.generate_pkce()
    assert len(verifier) >= 43
    assert len(challenge) >= 43
    assert verifier != challenge
    assert set(verifier) <= set(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    )
    assert set(auth_core.generate_state()) <= set(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    )

    claims = {"sub": "user_123", "email": "person@example.com"}
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    assert auth_core.decode_jwt_claims(f"header.{payload}.signature") == claims
    assert auth_core.decode_jwt_claims("malformed") == {}
    assert auth_core.decode_jwt_claims("") == {}


def test_rpc_method_modules_register_at_least_one_rpc_method() -> None:
    rpc_files = sorted((MODULE_SOURCE / "bridge" / "rpc_methods").glob("rpc_*.py"))
    assert rpc_files, "RPC method modules are required"
    missing_callables: list[str] = []
    for source_file in rpc_files:
        tree = ast.parse(
            source_file.read_text(encoding="utf-8"), filename=str(source_file)
        )
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
        tool_functions = [
            fn
            for fn in functions
            if any(
                isinstance(dec, ast.Name) and dec.id == "rpc_method"
                for dec in fn.decorator_list
            )
        ]
        if not tool_functions:
            missing_callables.append(source_file.name)
    assert (
        not missing_callables
    ), f"RPC modules without @rpc_method callables: {missing_callables}"


def test_every_tool_module_has_matching_rpc_module_or_intentional_calc_namespace() -> (
    None
):
    sys.path.insert(0, str(BRIDGE_DIR))
    from toolbar_catalog import TOOLBAR_OPERATIONS

    tool_files = sorted((MODULE_SOURCE / "bridge" / "tools").glob("*.py"))
    rpc_names = {
        path.name.removeprefix("rpc_")
        for path in (MODULE_SOURCE / "bridge" / "rpc_methods").glob("rpc_*.py")
    }
    toolbar_files = {f"{operation['tool_name']}.py" for operation in TOOLBAR_OPERATIONS}
    assert toolbar_files <= rpc_names
    missing = []
    for tool_file in tool_files:
        if tool_file.name.startswith("calc_") or tool_file.name in {
            "capture_view_baseline.py",
            "clear_view_baselines.py",
            "compare_views.py",
            "gather_context.py",
            "get_article.py",
            "get_ortho.py",
            "get_techdraw_page.py",
            "get_view.py",
            "get_view_with_overlays.py",
            "list_view_baselines.py",
            "read_spreadsheet.py",
            "report_issue.py",
            "suggest_feature.py",
            "web_search.py",
            "web_fetch.py",
        }:
            continue
        if tool_file.name not in rpc_names:
            missing.append(tool_file.name)
    assert (
        not missing
    ), f"Non-calculator tools require matching rpc_methods/rpc_* modules: {missing}"
