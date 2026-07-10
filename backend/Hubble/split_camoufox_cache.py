import os
import shutil
import sys
from pathlib import Path


def split_cache(cache: Path, parts_root: Path, num_parts: int) -> list[int]:
    entries = [p for p in cache.rglob("*") if p.is_symlink() or p.is_file()]
    entries.sort(key=lambda p: 0 if p.is_symlink() else p.stat().st_size, reverse=True)

    for index in range(num_parts):
        (parts_root / str(index)).mkdir(parents=True, exist_ok=True)

    sizes = [0] * num_parts
    for path in entries:
        target = min(range(num_parts), key=lambda index: sizes[index])
        dest = parts_root / str(target) / path.relative_to(cache)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            os.symlink(os.readlink(path), dest)
        else:
            shutil.copy2(path, dest)
            sizes[target] += path.stat().st_size
    return sizes


def main() -> None:
    cache = Path(sys.argv[1])
    parts_root = Path(sys.argv[2])
    num_parts = int(sys.argv[3])

    if not cache.is_dir():
        raise SystemExit(f"camoufox cache not found at {cache}")

    sizes = split_cache(cache, parts_root, num_parts)
    for index, size in enumerate(sizes):
        print(f"part {index}: {size} bytes")


if __name__ == "__main__":
    main()
