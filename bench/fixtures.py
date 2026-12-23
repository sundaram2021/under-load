"""Reproducible workloads and independent output oracles. Run outside timed samples."""

from array import array
from hashlib import sha256
from heapq import heappop, heappush
from pathlib import Path
import json
import random

DATA = Path("build/cases")
SEED = 1337
# side, routes or distinct IDs, events
CASES = {
    "startup": ("P", 0, 1),
    "city": ("R", 384, 6),
    "region": ("R", 2048, 2),
    "events": ("T", 4096, 200_000),
    "flood": ("T", 262144, 2_500_000),
    "hotspot": ("H", 4096, 1_000_000),
    "gigalog": ("T", 262144, 40_000_000),
}


def shortest(terrain, n, a, b):
    # Deliberately use plain Dijkstra, no padding or cyclic queue.
    if not terrain[a] or not terrain[b]:
        return -1
    best = array("I", [2**32 - 1]) * len(terrain)
    best[a] = 0
    queue = [(0, a)]
    while queue:
        d, u = heappop(queue)
        if u == b:
            return d
        if d != best[u]:
            continue
        for v in (u - n, u + n, u - 1 if u % n else -1, u + 1 if (u + 1) % n else -1):
            if 0 <= v < len(terrain) and terrain[v]:
                nd = d + terrain[v]
                if nd < best[v]:
                    best[v] = nd
                    heappush(queue, (nd, v))
    return -1


def routes(n, seed, count, random_edits=False):
    rng = random.Random(seed + n)
    lines = [f"R {n} {seed} {count}"]
    terrain = bytearray()
    x = seed
    for _ in range(n * n):
        x = (x * 48271) % 2147483647
        terrain.append((x % 11) % 10)
    out = []
    for i in range(count):
        if random_edits:
            a, b, cell = (rng.randrange(n * n) for _ in range(3))
            cost = rng.randrange(10)
        else:
            # Choose traversable endpoints at opposite corners. Alternate diagonals.
            edge = max(n // 10, 1)

            def endpoint(flip_r, flip_c):
                for _ in range(n * n * 2):
                    r, c = rng.randrange(edge), rng.randrange(edge)
                    t = (n - r - 1 if flip_r else r) * n + (n - c - 1 if flip_c else c)
                    if terrain[t]:
                        return t
                return 0

            a = endpoint(False, i % 2)
            b = endpoint(True, 1 - i % 2)
            cell = (n // 2) * n + n // 2
            cost = 0 if i % 2 == 0 else 1
        terrain[cell] = cost
        lines.append(f"{a} {b} {cell} {cost}")
        out.append(str(shortest(terrain, n, a, b)))
    return ("\n".join(lines) + "\n").encode(), ("\n".join(out + ["."]) + "\n").encode()


def telemetry(stream, n, count, seed, skew=False):
    rng = random.Random(seed)
    write = stream.write
    write(f"T {n} {count}\n".encode())
    # Reference uses last successful ordinal rather than the worker's streak counter.
    rows = {}
    for i in range(count):
        k = rng.randrange(n if not skew or i % 100 == 0 else min(n, 8))
        ms = rng.randrange(501)
        status = 503 if i % 17 == 0 else 200
        keep = i % 13 != 0
        path = "/dispatch/trip/" if keep else "/dispatcher/"
        write(f"{k} {ms} {status} {path}{i % 1024}\n".encode())
        if keep:
            a = rows.setdefault(k, [0, 0, 0, 0, 0, 0])
            a[0] += 1
            a[1] += ms
            a[2] = max(ms, a[2])
            if ms < 250 and status < 500:
                a[5] = a[0]
            else:
                a[3] += 1
            a[4] = max(a[4], a[0] - a[5])
    return (
        b"".join(
            (" ".join(map(str, [k, *rows[k][:5]])) + "\n").encode()
            for k in sorted(rows)
        )
        + b".\n"
    )


def digest(path):
    with open(path, "rb") as f:
        import hashlib

        return hashlib.file_digest(f, "sha256").hexdigest()


def prepare(names, seed=SEED):
    DATA.mkdir(parents=True, exist_ok=True)
    info = {}
    for name in names:
        typ, n, count = CASES[name]
        file = DATA / (name + ".in")
        with file.open("wb") as f:
            if typ == "P":
                f.write(b"P\n")
                expected = b".\n"
            elif typ == "R":
                data, expected = routes(n, seed, count)
                f.write(data)
            else:
                expected = telemetry(f, n, count, seed, typ == "H")
        info[name] = dict(
            seed=seed,
            kind=typ,
            size=n,
            units=count,
            bytes=file.stat().st_size,
            input=digest(file),
            output=sha256(expected).hexdigest(),
            answers=expected.decode().splitlines()[:-1] if typ == "R" else None,
        )
        print(name, file.stat().st_size, info[name]["answers"], flush=True)
    (DATA / "manifest.json").write_text(json.dumps(info, indent=2))
    return info


if __name__ == "__main__":
    import sys

    prepare(sys.argv[1:] or list(CASES)[:-1])
