"""A 16,777,216-cell grid with an independent heap solver and no memory cap."""

import random
from hashlib import sha256
from pathlib import Path
from .fixtures import routes, digest
from .run import COMMANDS, sample, system, save


def main():
    work = Path("build/continent")
    work.mkdir(exist_ok=True)
    path = work / "continent.in"
    data, expected = routes(4096, 1337, 2)
    path.write_bytes(data)
    meta = dict(
        kind="R",
        size=4096,
        seed=1337,
        units=2,
        bytes=len(data),
        input=digest(path),
        output=sha256(expected).hexdigest(),
        answers=expected.decode().splitlines()[:-1],
    )
    print(meta, flush=True)
    names = list(COMMANDS)
    random.Random(455).shuffle(names)
    result = dict(
        machine=system(), cases={"continent": meta}, samples=[], complete=False
    )
    for name in names:
        stat = sample(
            name,
            "continent",
            meta,
            0,
            result["machine"]["cpus"][-1],
            work=work,
            folder=work,
        )
        print(name, stat, flush=True)
        result["samples"].append(
            dict(case="continent", language=name, round=1, capMiB=0, **stat)
        )
        save(Path("build/continent.json"), result)
        if stat["status"] != "ok":
            raise RuntimeError(f"Map failed for {name}")
    result["complete"] = True
    save(Path("build/continent.json"), result)


if __name__ == "__main__":
    main()
