"""Run as python3 -m bench.run from the repository root on Linux."""

import argparse
import datetime as dt
import io
import json
import os
import platform
import random
import signal
import subprocess as sp
import time
from pathlib import Path
from .fixtures import CASES, DATA, SEED, digest, prepare, routes, telemetry

# Order is fixed everywhere, including the viewer. It never depends on measurements.
COMMANDS = {
    "Blood": ["build/blood"],
    "C++": ["build/cpp"],
    "Go": ["build/go"],
    "Java": ["java", "-cp", "build", "Dispatch"],
    "JavaScript": ["node", "src/dispatch.mjs"],
    "Python": ["python3", "-I", "src/dispatch.py"],
    "Rust": ["build/rust"],
}
BUILDS = {
    "Blood": ["blood", "build", "--release", "--opt", "3", "-o", "../../build/blood"],
    "C++": ["g++", "-std=c++20", "-O3", "-s", "src/dispatch.cpp", "-o", "build/cpp"],
    "Go": [
        "go",
        "build",
        "-trimpath",
        "-ldflags=-s -w",
        "-o",
        "build/go",
        "src/dispatch.go",
    ],
    "Java": ["javac", "-g:none", "-d", "build", "src/Dispatch.java"],
    "Rust": [
        "rustc",
        "-C",
        "opt-level=3",
        "-C",
        "codegen-units=1",
        "-C",
        "strip=symbols",
        "--edition=2021",
        "src/dispatch.rs",
        "-o",
        "build/rust",
    ],
}
VERSIONS = [
    "blood --version",
    "g++ --version",
    "go version",
    "java -version",
    "node --version",
    "python3 --version",
    "rustc --version",
    "clang --version",
]
SOURCES = [
    "blood/main.blood",
    "dispatch.cpp",
    "dispatch.go",
    "Dispatch.java",
    "dispatch.mjs",
    "dispatch.py",
    "dispatch.rs",
]


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def build():
    Path("build").mkdir(exist_ok=True)
    sp.run(["cc", "-O2", "bench/meter.c", "-o", "build/meter"], check=True)
    builds = {}
    for (name, run), version, file in zip(COMMANDS.items(), VERSIONS, SOURCES):
        cmd = BUILDS.get(name)
        output = Path(
            "build/Dispatch.class" if name == "Java" else run[0] if cmd else run[-1]
        )
        elapsed = []
        if cmd:
            output.unlink(missing_ok=True)
            for _ in range(2):
                t = time.monotonic()
                sp.run(cmd, cwd="src/blood" if name == "Blood" else ".", check=True)
                elapsed.append(round((time.monotonic() - t) * 1000, 3))
        version = sp.check_output(
            version.split(), stderr=sp.STDOUT, text=True
        ).splitlines()[0]
        print(name, version, elapsed, flush=True)
        builds[name] = dict(
            version=version,
            build=cmd,
            buildMs=elapsed,
            launch=run,
            bytes=output.stat().st_size,
            source=digest(Path("src") / file),
        )
    save(Path("build/builds.json"), builds)
    return builds


def check():
    data = io.BytesIO(Path("tests/example.in").read_bytes())
    data.seek(0, 2)
    expected = bytearray(Path("tests/example.out").read_bytes())
    for i in range(1, 41):
        test, answer = routes(1 + i % 24, i * 271, 20, True)
        data.write(test)
        expected.extend(answer)
        expected.extend(telemetry(data, 1 + i * 5, i * 111, i, i % 2))
    for name, cmd in COMMANDS.items():
        got = sp.run(
            cmd, input=data.getvalue(), stdout=sp.PIPE, check=True, timeout=120
        ).stdout
        if got != expected:
            mismatch = next(
                (i for i, (a, b) in enumerate(zip(got, expected)) if a != b),
                min(len(got), len(expected)),
            )
            raise ValueError(
                f"{name} differs at byte {mismatch}, got {got[mismatch : mismatch + 60]!r}"
            )
        print("Verified", name, flush=True)
    return dict(
        randomRoutes=800, telemetryRows=91020, mixedBatches=80, fixedExample=True
    )


def sample(
    name, case, meta, cap, cpu, *, work=Path("build"), command=None, folder=DATA
):
    file, report = work / "answer", work / "meter.json"
    report.unlink(missing_ok=True)
    cmd = [
        "taskset",
        "-c",
        str(cpu),
        "build/meter",
        str(cap),
        str(report),
        *(command or COMMANDS[name]),
    ]
    meter = os.getenv("UL_ENERGY_UJ")

    def joules():
        return int(Path(meter).read_text()) / 1e6 if meter else None

    with (folder / (case + ".in")).open("rb") as source, file.open("wb") as dest:
        before = joules()
        proc = sp.Popen(
            cmd, stdin=source, stdout=dest, stderr=sp.PIPE, start_new_session=True
        )
        try:
            _, err = proc.communicate(timeout=600)
        except sp.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            return dict(status="timeout")
        after = joules()
    if proc.returncode:
        raise RuntimeError(err.decode()[:512])
    record = json.loads(report.read_text())
    if before is not None and after >= before:
        record["packageJ"] = round(after - before, 6)
    record["output"] = digest(file)
    if record["overLimit"]:
        record["status"] = "memory"
    elif record["exit"]:
        record["status"] = "error"
    elif record["output"] != meta["output"]:
        record["status"] = "incorrect"
    else:
        record["status"] = "ok"
    return record


def system():
    model = next(
        (
            line.split(":")[-1].strip()
            for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("model name")
        ),
        "unknown",
    )
    return dict(
        os=platform.system(),
        kernel=platform.release(),
        arch=platform.machine(),
        model=model,
        cpus=sorted(os.sched_getaffinity(0)),
        utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="build and verify only")
    parser.add_argument(
        "--reuse-input", action="store_true", help="use verified local manifest"
    )
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--heavy", type=int, default=3)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument(
        "--giant", action="store_true", help="include 40M rows, needs 2 GB disk"
    )
    parser.add_argument("--out", type=Path, default=Path("build/batch.json"))
    args = parser.parse_args()
    if min(args.heavy, args.rounds) < 1:
        parser.error("Use positive round counts")
    builds = build()
    checks = check()
    if args.verify:
        return
    names = [k for k in CASES if args.giant or k != "gigalog"]
    if args.reuse_input:
        data = json.loads((DATA / "manifest.json").read_text())
        for key in names:
            if (
                data[key]["seed"] != args.seed
                or digest(DATA / (key + ".in")) != data[key]["input"]
            ):
                raise ValueError(f"Regenerate {key} input")
    else:
        data = prepare(names, args.seed)
    rng = random.Random(args.seed)
    machine = system()
    cpu = machine["cpus"][-1]
    rows = []
    results = dict(
        schema=1,
        machine=machine,
        cpu=cpu,
        builds=builds,
        checks=checks,
        cases=data,
        samples=rows,
        complete=False,
    )
    plans = [
        (k, 0, args.rounds if k in ("startup", "city", "events") else args.heavy)
        for k in names
    ] + [("flood", 64, args.heavy), ("flood", 128, args.heavy)]
    for i in range(max(args.rounds, args.heavy)):
        for case, cap, rounds in plans:
            if i >= rounds:
                continue
            order = list(COMMANDS)
            rng.shuffle(order)
            for name in order:
                stats = sample(name, case, data[case], cap, cpu)
                rows.append(
                    dict(language=name, case=case, round=i + 1, capMiB=cap, **stats)
                )
                print(
                    i + 1,
                    case,
                    cap,
                    name,
                    stats["status"],
                    stats.get("wallMs"),
                    flush=True,
                )
                save(args.out, results)
                if stats["status"] == "incorrect":
                    raise ValueError(f"invalid output: {case} / {name}")
    results["complete"] = True
    save(args.out, results)


if __name__ == "__main__":
    main()
