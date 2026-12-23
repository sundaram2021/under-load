"""High cardinality, changing reachability and sampled RSS thresholds."""

from hashlib import sha256
import random
import subprocess
from pathlib import Path
from .fixtures import digest
from .run import COMMANDS, SOURCES, sample, save, system

WORK = Path("build/pressure")
LIMITS = [0, 32, 64, 128, 256, 512, 1024]


def tenants(file, size):
    # Each pass visits all keys, jumping by an odd stride modulo a power of two.
    assert size > 0 and size & (size - 1) == 0
    with file.open("wb") as out:
        out.write(f"T {size} {4 * size}\n".encode())
        for offset, code, prefix in [
            (0, 200, "dispatch"),
            (1, 503, "dispatch"),
            (2, 200, "dispatcher"),
            (3, 200, "dispatch"),
        ]:
            for i in range(size):
                k = (i * 65537 + offset) % size
                ms = (k % 250, 17, 999, 250 + k % 251)[offset]
                out.write(f"{k} {ms} {code} /{prefix}/trip/{offset}\n".encode())
    expected = sha256()
    for k in range(size):
        peak = 250 + k % 251
        expected.update(f"{k} 3 {k % 250 + 17 + peak} {peak} 2 2\n".encode())
    expected.update(b".\n")
    return dict(units=4 * size, tenants=size, output=expected.hexdigest())


def barrier(file, side, pairs):
    # A sealed column divides the board. Opening a gate at row r forces
    # exactly 2*r vertical moves plus one traversal across the grid.
    assert side >= 3 and pairs > 0
    col = side // 2
    expected = sha256()
    with file.open("wb") as out:
        out.write(f"R {side} 934 {side * side + 1 + pairs * 2}\n".encode())
        for i in range(side * side):
            cost = int(i != 0 and i % side != col)
            out.write(f"0 0 {i} {cost}\n".encode())
            expected.update(b"-1\n")
        out.write(b"0 0 0 1\n")
        expected.update(b"0\n")
        for j in range(pairs):
            r = (j * 97 + 11) % side
            gate = r * side + col
            weight = j % 9 + 1
            out.write(f"0 {side - 1} {gate} {weight}\n0 {side - 1} {gate} 0\n".encode())
            expected.update(f"{side - 1 + 2 * r + weight - 1}\n-1\n".encode())
        expected.update(b".\n")
    return dict(
        units=pairs * 2, side=side, setup=side * side + 1, output=expected.hexdigest()
    )


def main():
    WORK.mkdir(exist_ok=True, parents=True)
    cases = {}
    for name, generate, args in [
        ("tenants", tenants, [2**20]),
        ("barrier", barrier, [128, 1024]),
    ]:
        path = WORK / (name + ".in")
        meta = generate(path, *args)
        cases[name] = dict(**meta, input=digest(path), bytes=path.stat().st_size)
        print(name, cases[name], flush=True)
    target = WORK / "bounded.mjs"
    target.unlink(missing_ok=True)
    subprocess.run(
        [
            "patch",
            "-s",
            "-o",
            str(target),
            "src/dispatch.mjs",
            "variants/bounded.patch",
        ],
        check=True,
    )
    variants = {
        "JavaScript": ["node", str(target)],
        "Java": [
            "java",
            "-Xms16m",
            "-Xmx128m",
            "-XX:+UseSerialGC",
            "-cp",
            "build",
            "Dispatch",
        ],
    }
    data = dict(
        schema=1,
        machine=system(),
        cases=cases,
        variants=variants,
        limits=LIMITS,
        sources={n: digest(Path("src") / f) for n, f in zip(COMMANDS, SOURCES)},
        samples=[],
        complete=False,
    )
    trials = [(lang, "tenants", cap, "base", 1) for lang in COMMANDS for cap in LIMITS]
    trials.extend(
        (lang, "barrier", 0, "base", i) for lang in COMMANDS for i in range(1, 4)
    )
    trials.extend(
        (lang, "tenants", cap, "tuned", 1) for lang in variants for cap in LIMITS
    )
    random.Random(239).shuffle(trials)
    for lang, case, cap, variant, rep in trials:
        row = sample(
            lang,
            case,
            cases[case],
            cap,
            data["machine"]["cpus"][-1],
            command=variants[lang] if variant == "tuned" else None,
            work=WORK,
            folder=WORK,
        )
        print(
            len(data["samples"]) + 1,
            lang,
            case,
            cap,
            variant,
            row["status"],
            row.get("peakKiB"),
            flush=True,
        )
        data["samples"].append(
            dict(
                language=lang, case=case, capMiB=cap, variant=variant, round=rep, **row
            )
        )
        save(Path("build/pressure.json"), data)
    data["complete"] = True
    save(Path("build/pressure.json"), data)
    if any(s["status"] not in ("ok", "memory") for s in data["samples"]):
        raise SystemExit("Inspect error records before publication")


if __name__ == "__main__":
    main()
