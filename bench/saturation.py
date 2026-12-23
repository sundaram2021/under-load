"""Run with an isolated UL_DSN. Recheck committed rows after a 25x burst."""

import asyncio
import json
import os
from pathlib import Path
from types import SimpleNamespace
from .live import Worker, service
from .fixtures import routes
from .run import COMMANDS, system


async def main():
    cfg = SimpleNamespace(rate=40, seconds=2, burst=25, delay=0.250, queue=32)
    data = dict(
        schema=1,
        machine=system(),
        jobs=64,
        side=96,
        seed=2478,
        **vars(cfg),
        languages={},
        clientTimeoutSeconds=15,
        run=os.getenv("GITHUB_RUN_ID"),
        commit=os.getenv("GITHUB_SHA"),
        complete=False,
    )
    jobs = [routes(data["side"], data["seed"] + i, 1) for i in range(data["jobs"])]
    out = Path("build/saturation.json")
    for lang in COMMANDS:
        team = [Worker(lang, cpu) for cpu in data["machine"]["cpus"][:2]]
        try:
            await asyncio.gather(*(w.boot() for w in team))
            for job in jobs[:8]:
                await asyncio.gather(*(w.ask(*job) for w in team))
            row = await service(team, jobs, cfg)
            print(lang, row["committed"], [x["ok"] for x in row["phases"]], flush=True)
            data["languages"][lang] = dict(http=row)
            data["complete"] = len(data["languages"]) == len(COMMANDS)
            tmp = out.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"
            )
            tmp.replace(out)
        finally:
            await asyncio.gather(*(w.stop() for w in team))


if __name__ == "__main__":
    if not os.getenv("UL_DSN"):
        raise SystemExit("Set UL_DSN to a temporary PostgreSQL instance")
    asyncio.run(main())
