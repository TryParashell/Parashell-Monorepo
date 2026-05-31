from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


FREECAD_INIT = "Init.py"
FREECAD_INITGUI = "InitGui.py"
PACKAGE_INIT = "__init__.py"
ALWAYS_ALLOWED_ASSETS = {"CMakeLists.txt"}


def compiled_init_basename(module: str) -> str:
    return f"_{module.lower()}_init"


def compiled_initgui_basename(module: str) -> str:
    return f"_{module.lower()}_initgui"


def render_setup_script(extensions: list[tuple[str, str]]) -> str:
    ext_lines = "\n".join(
        f'    Extension("{name}", ["{src}"]),' for src, name in extensions
    )
    return (
        "from setuptools import setup, Extension\n"
        "from Cython.Build import cythonize\n"
        "extensions = [\n"
        f"{ext_lines}\n"
        "]\n"
        "compiler_directives = {\n"
        '    "language_level": "3",\n'
        '    "always_allow_keywords": True,\n'
        '    "binding": False,\n'
        "}\n"
        "setup(\n"
        '    name="parashell_cython_module",\n'
        "    ext_modules=cythonize(extensions, compiler_directives=compiler_directives),\n"
        ")\n"
    )


def collect_extensions(
    module: str,
    source_dir: Path,
    work_dir: Path,
    skip_compile: set[str],
) -> list[tuple[str, str]]:
    extensions: list[tuple[str, str]] = []

    for entry in sorted(source_dir.iterdir()):
        if not entry.is_file():
            continue
        if entry.name in ALWAYS_ALLOWED_ASSETS:
            continue
        if entry.suffix != ".py":
            continue
        if entry.name in skip_compile:
            continue

        if entry.name == FREECAD_INIT:
            target_name = compiled_init_basename(module)
        elif entry.name == FREECAD_INITGUI:
            target_name = compiled_initgui_basename(module)
        elif entry.name == PACKAGE_INIT:
            content = entry.read_text(encoding="utf-8").strip()
            if not content:
                continue
            target_name = "__init__"
        else:
            target_name = entry.stem

        target_filename = f"{target_name}.py"
        target_path = work_dir / target_filename

        if target_path.exists():
            raise SystemExit(
                f"Naming collision: '{target_filename}' already staged. "
                f"Source file '{entry.name}' would overwrite an existing target."
            )

        shutil.copy2(entry, target_path)
        extensions.append((target_filename, target_name))

    return extensions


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

    try:
        extensions = collect_extensions(module, source_dir, work_dir, skip_compile)
        if not extensions:
            raise SystemExit(f"No Python source files to compile in {source_dir}")

        setup_path = work_dir / "setup_cython.py"
        setup_path.write_text(render_setup_script(extensions), encoding="utf-8")

        env = os.environ.copy()
        for flag in ("CFLAGS", "CXXFLAGS"):
            env[flag] = re.sub(r"\s-g\b", "", env.get(flag, "")) + " -g0"

        subprocess.run(
            [sys.executable, setup_path.name, "build_ext", "--inplace"],
            cwd=str(work_dir),
            check=True,
            env=env,
        )

        produced: list[Path] = []
        for compiled in work_dir.iterdir():
            if compiled.is_file() and compiled.suffix in (".so", ".pyd"):
                if compiled.suffix == ".so":
                    subprocess.run(["strip", "--strip-all", str(compiled)], check=False)
                elif compiled.suffix == ".pyd":
                    subprocess.run(["strip", str(compiled)], check=False)
                shutil.copy2(compiled, output_dir / compiled.name)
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
        help="Module folder name under Parashell-Modules/Source/",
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
