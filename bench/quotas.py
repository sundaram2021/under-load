"""After bench.native, run CPU quota and output buffering experiments."""

import json
import os
from pathlib import Path
import random
import subprocess as sp
from .native import container, emit
from .fixtures import DATA, digest
from .run import COMMANDS, save, system


def main():
    meta = json.loads((DATA / "manifest.json").read_text())["flood"]
    if digest(DATA / "flood.in") != meta["input"]:
        raise ValueError("Rebuild the flood case")
    out = Path("build/bounded.mjs")
    out.unlink(missing_ok=True)
    sp.run(
        ["patch", "-s", "-o", str(out), "src/dispatch.mjs", "variants/bounded.patch"],
        check=True,
    )
    info = dict(
        machine=system(),
        case=meta,
        commit=os.getenv("GITHUB_SHA"),
        run=os.getenv("GITHUB_RUN_ID"),
        energyCounterAvailable=any(
            os.access(p, os.R_OK)
            for p in Path("/sys/class/powercap").glob("*/energy_uj")
        ),
    )
    emit("quota.info", info)
    data = dict(**info, languages={}, variants={})
    failed = False
    for name in COMMANDS:
        for tuned in [False, True] if name in ("JavaScript", "Java") else [False]:
            probes = []
            for rep in range(1, 4):
                grid = [(64, 1)] if tuned else [(512, 0.5), (512, 1), (512, 2), (64, 1)]
                random.Random(77 + rep).shuffle(grid)
                probes.extend((m, c, rep) for m, c in grid)
            if not tuned:
                probes.append((32, 1, 1))
            row = container(name, meta, probes=probes, tuned=tuned)
            group = "variants" if tuned else "languages"
            data[group][name] = row
            emit("quota." + group + "." + name, row)
            save(Path("build/quotas.json"), data)
            for s in row["limits"]:
                # Resource failures at low memory are observations. A zero-exit
                # wrong answer or a failed 512 MiB control fails the job.
                failed |= not s["ok"] and (s["mib"] == 512 or s["exit"] == 0)
    if failed:
        raise SystemExit("Inspect quota controls and output checks")


if __name__ == "__main__":
    main()
