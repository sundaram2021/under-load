"""Follow-up to the flood test. Keep these probes separate from the baseline."""

import json
import random
import subprocess as sp
from pathlib import Path

from .fixtures import DATA, digest
from .run import sample, save, system

WORK = Path("build/tuning")


def main():
    WORK.mkdir(exist_ok=True)
    sp.run(
        [
            "patch",
            "-s",
            "-o",
            str(WORK / "bounded.mjs"),
            "src/dispatch.mjs",
            "variants/bounded.patch",
        ],
        check=True,
    )
    cases = {
        "Java": [
            "java",
            "-Xms16m",
            "-Xmx32m",
            "-XX:+UseSerialGC",
            "-cp",
            "build",
            "Dispatch",
        ],
        "JavaScript": ["node", str(WORK / "bounded.mjs")],
    }
    meta = json.loads((DATA / "manifest.json").read_text())["flood"]
    if digest(DATA / "flood.in") != meta["input"]:
        raise ValueError("wrong flood dataset")
    results = dict(
        machine=system(),
        commands=cases,
        cases={"flood": meta},
        samples=[],
        complete=False,
    )
    rng = random.Random(22)
    for rep in range(1, 4):
        order = [(name, cap) for name in cases for cap in (0, 64, 128)]
        rng.shuffle(order)
        for name, cap in order:
            row = sample(
                name,
                "flood",
                meta,
                cap,
                results["machine"]["cpus"][-1],
                command=cases[name],
                work=WORK,
            )
            if row["status"] not in ("ok", "memory"):
                raise RuntimeError(row)
            print(rep, name, cap, row["status"], row["peakKiB"], flush=True)
            results["samples"].append(
                dict(language=name, case="flood", round=rep, capMiB=cap, **row)
            )
            save(Path("build/tuning.json"), results)
    results["complete"] = True
    save(Path("build/tuning.json"), results)


if __name__ == "__main__":
    main()
