"""One complete, independently checked 40-million-line pass per engine."""

import argparse
import json
from pathlib import Path
import random

from . import fixtures
from .run import COMMANDS, sample, system, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-input", action="store_true")
    args = parser.parse_args()
    work = Path("build/large")
    work.mkdir(exist_ok=True)
    if not args.reuse_input:
        fixtures.DATA = work
        fixtures.prepare(["gigalog"])
    meta = json.loads((work / "manifest.json").read_text())["gigalog"]
    if fixtures.digest(work / "gigalog.in") != meta["input"]:
        raise ValueError("input mismatch")
    order = list(COMMANDS)
    random.Random(741).shuffle(order)
    result = dict(machine=system(), cases={"gigalog": meta}, samples=[], complete=False)
    for name in order:
        stat = sample(
            name,
            "gigalog",
            meta,
            0,
            result["machine"]["cpus"][-1],
            work=work,
            folder=work,
        )
        print(name, stat, flush=True)
        result["samples"].append(
            dict(case="gigalog", language=name, round=1, capMiB=0, **stat)
        )
        save(Path("build/large.json"), result)
        if stat["status"] == "incorrect":
            raise ValueError("large replay validation failed")
    result["complete"] = True
    save(Path("build/large.json"), result)


if __name__ == "__main__":
    main()
