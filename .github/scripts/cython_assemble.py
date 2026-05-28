from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def compiled_init_basename(module: str) -> str:
    return f"_{module.lower()}_init"


def compiled_initgui_basename(module: str) -> str:
    return f"_{module.lower()}_initgui"


def wrapper_init_source(module: str) -> str:
    target = compiled_init_basename(module)
    return (
        "import os\n"
        "import sys\n"
        "_addon_dir = os.path.dirname(os.path.abspath(__file__))\n"
        "if _addon_dir not in sys.path:\n"
        "    sys.path.insert(0, _addon_dir)\n"
        f"import {target}\n"
    )


def wrapper_initgui_source(module: str) -> str:
    target = compiled_initgui_basename(module)
    return (
        "import os\n"
        "import sys\n"
        "_addon_dir = os.path.dirname(os.path.abspath(__file__))\n"
        "if _addon_dir not in sys.path:\n"
        "    sys.path.insert(0, _addon_dir)\n"
        f"import {target}\n"
    )


def copy_compiled_binaries(binaries_dirs: list[Path], output_dir: Path) -> int:
    copied = 0
    seen: dict[str, Path] = {}

    for bin_dir in binaries_dirs:
        if not bin_dir.is_dir():
            continue
        for binary in sorted(bin_dir.iterdir()):
            if not binary.is_file():
                continue
            if binary.suffix not in (".so", ".pyd"):
                continue
            if binary.name in seen:
                raise SystemExit(
                    f"Duplicate compiled binary '{binary.name}' from "
                    f"{seen[binary.name]} and {bin_dir}. Each platform "
                    f"build must produce uniquely-tagged extensions."
                )
            shutil.copy2(binary, output_dir / binary.name)
            seen[binary.name] = bin_dir
            copied += 1

    return copied


def copy_assets(source_dir: Path, output_dir: Path, skip_compile: set[str]) -> None:
    for entry in sorted(source_dir.iterdir()):
        if not entry.is_file():
            continue
        if entry.suffix == ".py" and entry.name not in skip_compile:
            continue
        shutil.copy2(entry, output_dir / entry.name)


def write_wrappers(module: str, output_dir: Path) -> None:
    (output_dir / "Init.py").write_text(wrapper_init_source(module), encoding="utf-8")
    (output_dir / "InitGui.py").write_text(wrapper_initgui_source(module), encoding="utf-8")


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

    binary_count = copy_compiled_binaries(binaries_dirs, output_dir)
    if binary_count == 0:
        raise SystemExit(
            f"No compiled binaries found for module '{module}'. "
            f"Searched in: {[str(p) for p in binaries_dirs]}"
        )

    copy_assets(source_dir, output_dir, skip_compile)
    write_wrappers(module, output_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble compiled Cython artifacts into a FreeCAD addon folder")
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
