from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import bridge_tool_gating


FREECAD_INIT = "Init.py"
FREECAD_INITGUI = "InitGui.py"
PACKAGE_INIT = "__init__.py"
ALWAYS_ALLOWED_ASSETS = {"CMakeLists.txt"}
ASSET_DIR_NAMES = {"data"}


def compiled_init_basename(module: str) -> str:
    return f"_{module.lower()}_init"


def compiled_initgui_basename(module: str) -> str:
    return f"_{module.lower()}_initgui"


def _profiling_enabled() -> bool:
    return os.environ.get("PARASHELL_CYTHON_PROFILE", "0").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _configure_ccache(env: dict[str, str]) -> bool:
    ccache = shutil.which("ccache")
    if not ccache:
        return False
    base_cc = env.get("CC", "cc").strip() or "cc"
    base_cxx = env.get("CXX", "c++").strip() or "c++"
    if "ccache" not in base_cc:
        env["CC"] = f"{ccache} {base_cc}"
    if "ccache" not in base_cxx:
        env["CXX"] = f"{ccache} {base_cxx}"
    return True


def _configure_windows_cache(env: dict[str, str]) -> bool:
    existing = env.get("CYTHON_COMPILER_LAUNCHER", "").strip()
    if existing:
        return True
    launcher = shutil.which("sccache") or shutil.which("ccache")
    if not launcher:
        return False
    env["CYTHON_COMPILER_LAUNCHER"] = launcher
    return True


def _configure_compiler_cache(env: dict[str, str]) -> bool:
    if sys.platform.startswith("win"):
        return _configure_windows_cache(env)
    return _configure_ccache(env)


def _build_jobs() -> int:
    override = os.environ.get("PARASHELL_CYTHON_JOBS", "").strip()
    if override:
        try:
            value = int(override)
        except ValueError:
            value = 0
        if value > 0:
            return value
    return os.cpu_count() or 1


def render_setup_script(extensions: list[tuple[str, str]], nthreads: int) -> str:
    profile = _profiling_enabled()
    macros = '[("CYTHON_TRACE", "1"), ("CYTHON_TRACE_NOGIL", "1")]' if profile else "[]"
    ext_lines = "\n".join(
        f'    Extension("{name}", ["{src}"], define_macros={macros}),'
        for src, name in extensions
    )
    directives = (
        '    "language_level": "3",\n'
        '    "always_allow_keywords": True,\n'
        '    "binding": True,\n'
    )
    if profile:
        directives += '    "profile": True,\n    "linetrace": True,\n'
    return (
        "import os\n"
        "import multiprocessing\n"
        "from setuptools import setup, Extension\n"
        "from setuptools.command.build_ext import build_ext as _build_ext\n"
        "from Cython.Build import cythonize\n"
        "extensions = [\n"
        f"{ext_lines}\n"
        "]\n"
        "compiler_directives = {\n"
        f"{directives}"
        "}\n"
        "class build_ext(_build_ext):\n"
        "    def build_extensions(self):\n"
        '        launcher = os.environ.get("CYTHON_COMPILER_LAUNCHER", "").strip()\n'
        '        if launcher and getattr(self.compiler, "compiler_type", "") == "msvc":\n'
        "            self.compiler.initialize()\n"
        "            inner_spawn = self.compiler.spawn\n"
        "            def spawn(cmd, **kwargs):\n"
        '                if cmd and os.path.basename(str(cmd[0])).lower() == "cl.exe":\n'
        "                    adjusted = []\n"
        "                    for arg in cmd:\n"
        '                        if len(arg) > 3 and arg[0] in "/-" and arg[1:3] in ("Tc", "Tp"):\n'
        "                            adjusted.append(arg[3:])\n"
        "                        else:\n"
        "                            adjusted.append(arg)\n"
        "                    cmd = [launcher, *adjusted]\n"
        "                return inner_spawn(cmd, **kwargs)\n"
        "            self.compiler.spawn = spawn\n"
        "        super().build_extensions()\n"
        'if __name__ == "__main__":\n'
        "    multiprocessing.freeze_support()\n"
        "    setup(\n"
        '        name="parashell_cython_module",\n'
        "        ext_modules=cythonize(\n"
        "            extensions,\n"
        "            compiler_directives=compiler_directives,\n"
        f"            nthreads={nthreads},\n"
        "        ),\n"
        '        cmdclass={"build_ext": build_ext},\n'
        "    )\n"
    )


def collect_extensions(
    module: str,
    source_dir: Path,
    work_dir: Path,
    skip_compile: set[str],
    tool_exclusion_active: bool = False,
) -> tuple[list[tuple[str, str]], dict[str, str]]:
    extensions: list[tuple[str, str]] = []
    out_subdirs: dict[str, str] = {}

    for entry in sorted(source_dir.rglob("*")):
        if not entry.is_file():
            continue
        rel = entry.relative_to(source_dir)
        if any(part == "__pycache__" for part in rel.parts):
            continue
        if bridge_tool_gating.is_excluded(rel.as_posix(), tool_exclusion_active):
            continue
        if any(part in ASSET_DIR_NAMES for part in rel.parts):
            continue
        if entry.name in ALWAYS_ALLOWED_ASSETS:
            continue
        if entry.suffix != ".py":
            continue
        if entry.name in skip_compile or rel.as_posix() in skip_compile:
            continue

        is_top_level = len(rel.parts) == 1

        if is_top_level and entry.name == FREECAD_INIT:
            target_name = compiled_init_basename(module)
            cython_name = target_name
        elif is_top_level and entry.name == FREECAD_INITGUI:
            target_name = compiled_initgui_basename(module)
            cython_name = target_name
        elif entry.name == PACKAGE_INIT:
            content = entry.read_text(encoding="utf-8").strip()
            if not content:
                continue
            if is_top_level:
                target_name = "__init__"
                cython_name = f"{module}.__init__"
            else:
                target_name = f"{rel.parent.name}__init__"
                cython_name = target_name
        else:
            target_name = entry.stem
            cython_name = target_name

        out_subdir = "" if is_top_level else rel.parent.as_posix()

        target_filename = f"{target_name}.py"
        target_path = work_dir / target_filename

        if target_path.exists():
            raise SystemExit(
                f"Naming collision: '{target_filename}' already staged. "
                f"Source file '{rel.as_posix()}' would overwrite an existing target."
            )

        shutil.copy2(entry, target_path)
        extensions.append((target_filename, cython_name))
        out_subdirs[target_name] = out_subdir

    return extensions, out_subdirs


def _strip_build_rpath(path: Path) -> None:
    if path.suffix != ".so":
        return
    if sys.platform.startswith("linux"):
        patchelf = shutil.which("patchelf")
        if patchelf is not None:
            subprocess.run([patchelf, "--remove-rpath", str(path)], check=False)
        return
    if sys.platform == "darwin":
        otool = shutil.which("otool")
        install_name_tool = shutil.which("install_name_tool")
        if otool is None or install_name_tool is None:
            return
        listing = subprocess.run(
            [otool, "-l", str(path)],
            check=False,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
        rpaths: list[str] = []
        for index, line in enumerate(listing):
            if "LC_RPATH" not in line:
                continue
            for follow in listing[index + 1 : index + 4]:
                candidate = follow.strip()
                if candidate.startswith("path "):
                    rpaths.append(candidate.split(" ", 2)[1])
                    break
        for rpath in rpaths:
            if "hostedtoolcache" in rpath or "/Python/" in rpath:
                subprocess.run(
                    [install_name_tool, "-delete_rpath", rpath, str(path)],
                    check=False,
                )


def _strip_symbols(path: Path) -> None:
    if path.suffix == ".pyd":
        subprocess.run(["strip", str(path)], check=False)
        return
    if sys.platform == "darwin":
        subprocess.run(["strip", "-x", str(path)], check=False)
        return
    subprocess.run(["strip", "--strip-all", str(path)], check=False)


def compile_module(
    module: str,
    source_dir: Path,
    output_dir: Path,
    skip_compile: set[str],
) -> None:
    if not source_dir.is_dir():
        raise SystemExit(f"Source directory not found: {source_dir}")

    for skipped in skip_compile:
        if not (source_dir / skipped).is_file():
            existing = sorted(p.name for p in source_dir.iterdir() if p.is_file())
            raise SystemExit(
                f"skip_compile entry '{skipped}' not found in {source_dir}. "
                f"Files present: {existing}"
            )

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    work_dir = output_dir.parent / f"_cython_work_{module}"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)

    tool_exclusion_active = bridge_tool_gating.exclusion_active(module)

    try:
        extensions, out_subdirs = collect_extensions(
            module, source_dir, work_dir, skip_compile, tool_exclusion_active
        )
        if not extensions:
            raise SystemExit(f"No Python source files to compile in {source_dir}")

        jobs = _build_jobs()
        setup_path = work_dir / "setup_cython.py"
        setup_path.write_text(render_setup_script(extensions, jobs), encoding="utf-8")

        for _src, cython_name in extensions:
            if "." in cython_name:
                package_dir = Path(cython_name.replace(".", os.sep)).parent
                (work_dir / package_dir).mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        for flag in ("CFLAGS", "CXXFLAGS"):
            env[flag] = re.sub(r"\s-g\b", "", env.get(flag, "")) + " -g0"
        _configure_compiler_cache(env)

        subprocess.run(
            [
                sys.executable,
                setup_path.name,
                "build_ext",
                "--inplace",
                "-j",
                str(jobs),
            ],
            cwd=str(work_dir),
            check=True,
            env=env,
        )

        produced: list[Path] = []
        strip_available = shutil.which("strip") is not None
        for compiled in work_dir.rglob("*"):
            rel_parts = compiled.relative_to(work_dir).parts
            if rel_parts and rel_parts[0] == "build":
                continue
            if compiled.is_file() and compiled.suffix in (".so", ".pyd"):
                _strip_build_rpath(compiled)
                if strip_available:
                    _strip_symbols(compiled)
                stem = compiled.name.split(".")[0]
                subdir = out_subdirs.get(stem, "")
                dest_dir = output_dir / subdir if subdir else output_dir
                dest_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(compiled, dest_dir / compiled.name)
                produced.append(compiled)

        if len(produced) != len(extensions):
            produced_names = {p.name for p in produced}
            expected_names = {name for _, name in extensions}
            raise SystemExit(
                f"Expected {len(extensions)} compiled extensions but produced "
                f"{len(produced)}. Got: {sorted(produced_names)}, "
                f"expected basenames: {sorted(expected_names)}"
            )
    finally:
        if work_dir.exists():
            shutil.rmtree(work_dir)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compile a Parashell module to Cython extensions"
    )
    parser.add_argument(
        "--module",
        required=True,
        help="Module folder name under modules/src",
    )
    parser.add_argument(
        "--source-dir", required=True, help="Path to the module source directory"
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Path where compiled .so/.pyd files will be written",
    )
    parser.add_argument(
        "--skip-compile",
        nargs="*",
        default=[],
        help="Filenames to ship as plain Python without Cython compilation",
    )
    parser.add_argument(
        "--skip-compile-json",
        default=None,
        help="JSON array of filenames to ship as plain Python (alternative to --skip-compile)",
    )
    args = parser.parse_args()

    skip = list(args.skip_compile)
    if args.skip_compile_json:
        import json

        parsed = json.loads(args.skip_compile_json)
        if not isinstance(parsed, list) or not all(isinstance(x, str) for x in parsed):
            raise SystemExit("--skip-compile-json must be a JSON array of strings")
        skip.extend(parsed)

    compile_module(
        args.module,
        Path(args.source_dir),
        Path(args.output_dir),
        {s.strip() for s in skip if s.strip()},
    )


if __name__ == "__main__":
    main()
