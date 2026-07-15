from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import bridge_tool_gating


ALWAYS_ALLOWED_ASSETS = {"CMakeLists.txt"}


def compiled_init_basename(module: str) -> str:
    return f"_{module.lower()}_init"


def compiled_initgui_basename(module: str) -> str:
    return f"_{module.lower()}_initgui"


def wrapper_init_source(module: str) -> str:
    target = compiled_init_basename(module)
    return f"import {target}\n"


def wrapper_initgui_source(module: str) -> str:
    target = compiled_initgui_basename(module)
    return f"import {target}\n"


def copy_compiled_binaries(
    binaries_dirs: list[Path],
    output_dir: Path,
    tool_exclusion_active: bool = False,
) -> int:
    copied = 0
    seen: dict[str, Path] = {}

    for bin_dir in binaries_dirs:
        if not bin_dir.is_dir():
            continue
        for binary in sorted(bin_dir.rglob("*")):
            if not binary.is_file():
                continue
            if binary.suffix not in (".so", ".pyd"):
                continue
            rel = binary.relative_to(bin_dir)
            if bridge_tool_gating.is_excluded_tool(
                rel.as_posix(), tool_exclusion_active
            ):
                continue
            key = rel.as_posix()
            if key in seen:
                raise SystemExit(
                    f"Duplicate compiled binary '{key}' from "
                    f"{seen[key]} and {bin_dir}. Each platform "
                    f"build must produce uniquely-tagged extensions."
                )
            dest = output_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(binary, dest)
            seen[key] = bin_dir
            copied += 1

    return copied


def copy_assets(source_dir: Path, output_dir: Path, skip_compile: set[str]) -> None:
    for entry in sorted(source_dir.rglob("*")):
        if not entry.is_file():
            continue
        rel = entry.relative_to(source_dir)
        if any(part == "__pycache__" for part in rel.parts):
            continue
        if entry.name in ALWAYS_ALLOWED_ASSETS:
            _copy_into(entry, output_dir / rel)
            continue
        if entry.suffix == ".py":
            if rel.as_posix() in skip_compile or entry.name in skip_compile:
                _copy_into(entry, output_dir / rel)
            continue
        _copy_into(entry, output_dir / rel)


def _copy_into(source: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)


def audit_no_unwrapped_python(output_dir: Path, allowed: set[str]) -> None:
    leaks = sorted(
        p.relative_to(output_dir).as_posix()
        for p in output_dir.rglob("*")
        if p.is_file() and p.suffix == ".py" and p.name not in allowed
    )
    if leaks:
        raise SystemExit(f"Refusing to publish unwrapped Python source: {leaks}.")


def write_wrappers(module: str, output_dir: Path) -> None:
    (output_dir / "Init.py").write_text(wrapper_init_source(module), encoding="utf-8")
    (output_dir / "InitGui.py").write_text(
        wrapper_initgui_source(module), encoding="utf-8"
    )


def assemble_module(
    module: str,
    source_dir: Path,
    binaries_dirs: list[Path],
    output_dir: Path,
    skip_compile: set[str],
) -> None:
    if not source_dir.is_dir():
        raise SystemExit(f"Source directory not found: {source_dir}")

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    tool_exclusion_active = bridge_tool_gating.exclusion_active(module)
    binary_count = copy_compiled_binaries(
        binaries_dirs, output_dir, tool_exclusion_active
    )
    if binary_count == 0:
        raise SystemExit(
            f"No compiled binaries found for module '{module}'. "
            f"Searched in: {[str(p) for p in binaries_dirs]}"
        )

    copy_assets(source_dir, output_dir, skip_compile)
    write_wrappers(module, output_dir)

    allowed_py = {"Init.py", "InitGui.py"} | skip_compile
    audit_no_unwrapped_python(output_dir, allowed_py)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Assemble compiled Cython artifacts into a FreeCAD addon folder"
    )
    parser.add_argument("--module", required=True)
    parser.add_argument("--source-dir", required=True)
    parser.add_argument("--binaries-dirs", nargs="+", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument(
        "--skip-compile",
        nargs="*",
        default=[],
        help="Filenames shipped as plain Python (must match the compile step)",
    )
    parser.add_argument(
        "--skip-compile-json",
        default=None,
        help="JSON array of filenames shipped as plain Python (alternative to --skip-compile)",
    )
    args = parser.parse_args()

    skip = list(args.skip_compile)
    if args.skip_compile_json:
        import json

        parsed = json.loads(args.skip_compile_json)
        if not isinstance(parsed, list) or not all(isinstance(x, str) for x in parsed):
            raise SystemExit("--skip-compile-json must be a JSON array of strings")
        skip.extend(parsed)

    assemble_module(
        args.module,
        Path(args.source_dir),
        [Path(p) for p in args.binaries_dirs],
        Path(args.output_dir),
        {s.strip() for s in skip if s.strip()},
    )


if __name__ == "__main__":
    main()
