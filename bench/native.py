"""Native controls and Docker resource limits for public Linux runners."""

from datetime import datetime
import json
import os
import random
import subprocess as sp
import tempfile
from pathlib import Path
from .run import build, check, sample, save, system, COMMANDS
from .fixtures import DATA, digest, prepare


def emit(key, value):
    # One record per line so public workflow logs contain the raw evidence.
    print("ULRESULT", json.dumps([key, value], separators=(",", ":")), flush=True)


def docker(*args):
    return sp.check_output(["docker", *args], text=True, timeout=300).strip()


def container(name, meta, *, probes=None, tuned=False):
    run = COMMANDS[name]
    base, file, entry = {
        "Java": (
            "eclipse-temurin:21-jre",
            "build/Dispatch.class",
            ["java", "-cp", "/app", "Dispatch"],
        ),
        "Python": (
            "python:3.12-slim-bookworm",
            run[-1],
            ["python3", "-I", "/app/dispatch.py"],
        ),
        "JavaScript": ("node:24-bookworm-slim", run[-1], ["node", "/app/dispatch.mjs"]),
    }.get(name, ("debian:trixie-slim", run[0], ["/app/" + Path(run[0]).name]))
    if tuned and name == "JavaScript":
        file = "build/bounded.mjs"
        entry = ["node", "/app/bounded.mjs"]
    if tuned and name == "Java":
        entry[1:1] = ["-Xms16m", "-Xmx32m", "-XX:+UseSerialGC"]
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        binary = p / Path(file).name
        binary.write_bytes(Path(file).read_bytes())
        binary.chmod(0o755)
        docker("pull", base)
        pinned = docker("image", "inspect", "-f", "{{index .RepoDigests 0}}", base)
        (p / "Dockerfile").write_text(
            f"FROM {pinned}\nCOPY {binary.name} /app/{binary.name}\nENTRYPOINT {json.dumps(entry)}\n"
        )
        image = docker("build", "-q", d).splitlines()[-1]
        size = int(docker("image", "inspect", "-f", "{{.Size}}", image))
        row = dict(
            base=pinned,
            image=image,
            imageBytes=size,
            entry=entry,
            binary=digest(binary),
            limits=[],
        )
        for mib, cpu, trial in probes or [(m, 1, 1) for m in (64, 128, 256, 512)]:
            cid = docker(
                "create",
                "-i",
                "--read-only",
                "--network=none",
                f"--cpus={cpu}",
                f"--memory={mib}m",
                f"--memory-swap={mib}m",
                image,
            )
            try:
                answer = p / "answer"
                with (DATA / "flood.in").open("rb") as src, answer.open("wb") as out:
                    proc = sp.run(
                        ["docker", "start", "-ai", cid],
                        stdin=src,
                        stdout=out,
                        stderr=sp.PIPE,
                        timeout=150,
                    )
                state = json.loads(docker("inspect", "-f", "{{json .State}}", cid))
                output = digest(answer)
                row["limits"].append(
                    dict(
                        mib=mib,
                        cpus=cpu,
                        trial=trial,
                        wallMs=round(
                            1000
                            * (
                                datetime.fromisoformat(state["FinishedAt"])
                                - datetime.fromisoformat(state["StartedAt"])
                            ).total_seconds(),
                            3,
                        ),
                        exit=state["ExitCode"],
                        oom=state["OOMKilled"],
                        output=output,
                        ok=proc.returncode == 0
                        and state["ExitCode"] == 0
                        and not state["OOMKilled"]
                        and output == meta["output"],
                        diagnostic=proc.stderr.decode(errors="replace")[:160],
                    )
                )
            finally:
                docker("rm", "-f", cid)
        return row


def main():
    versions = build()
    checks = check()
    cases = prepare(["city", "flood"])
    machine = system()
    info = dict(
        machine=machine,
        cases=cases,
        checks=checks,
        commit=os.getenv("GITHUB_SHA"),
        run=os.getenv("GITHUB_RUN_ID"),
    )
    emit("info", info)
    rows = {k: dict(build=v, samples=[]) for k, v in versions.items()}
    for i in range(3):
        order = list(COMMANDS)
        random.Random(i + 98).shuffle(order)
        for name in order:
            for case in cases:
                result = sample(name, case, cases[case], 0, machine["cpus"][0])
                rows[name]["samples"].append(dict(case=case, trial=i + 1, **result))
    failed = False
    for name, row in rows.items():
        emit("native." + name, row)
        failed |= any(r["status"] != "ok" for r in row["samples"])
    for name, row in rows.items():
        try:
            record = container(name, cases["flood"])
            failed |= not record["limits"][-1]["ok"]
        except (sp.SubprocessError, OSError, ValueError) as exc:
            record = {"error": str(exc)[:300]}
            failed = True
        emit("container." + name, record)
        row["container"] = record
    save(Path("build/native.json"), dict(info=info, languages=rows))
    if failed:
        raise SystemExit("Check native results and 512 MiB controls")


if __name__ == "__main__":
    main()
