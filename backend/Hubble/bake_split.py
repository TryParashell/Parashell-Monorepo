import heapq
import os
import shutil
import sys

base = sys.argv[1]
out = sys.argv[2]
buckets = int(sys.argv[3])

entries = []
for dirpath, _, filenames in os.walk(base):
    for name in filenames:
        path = os.path.join(dirpath, name)
        size = 0 if os.path.islink(path) else os.path.getsize(path)
        entries.append((size, path))

entries.sort(reverse=True)

heap = [(0, index) for index in range(buckets)]
heapq.heapify(heap)

for size, path in entries:
    total, index = heapq.heappop(heap)
    rel = os.path.relpath(path, base)
    dest = os.path.join(out, str(index), rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.islink(path):
        os.symlink(os.readlink(path), dest)
    else:
        shutil.copy2(path, dest)
    heapq.heappush(heap, (total + size, index))
