"""Run seven long-lived workers in parallel, checkpointing the same processes.

Each round sends exactly the same precomputed job to every worker. A slow
worker delays the next round for everyone. This tests stability, not speed.
"""

import argparse
import asyncio
from hashlib import sha256
import io
import time
from pathlib import Path

from .fixtures import routes, telemetry, digest
from .live import Worker
from .run import COMMANDS, SOURCES, save, system


def make_jobs():
    jobs = [routes(48 + 8 * (i % 5), 911 + i, 2) for i in range(24)]
    for i in range(8):
        stream = io.BytesIO()
        expected = telemetry(stream, 128, 1500, 61 + i, i % 2)
        jobs.insert(i * 4, (stream.getvalue(), expected))
    return jobs


async def main(seconds, interval, target):
    jobs = make_jobs()
    cores = system()["cpus"]
    group = [Worker(name, cores[i % len(cores)]) for i, name in enumerate(COMMANDS)]
    data = dict(
        schema=1,
        machine=system(),
        targetSeconds=seconds,
        secondsBetweenRounds=interval,
        complete=False,
        checkpoints=[],
        input=sha256(b"".join(a for a, _ in jobs)).hexdigest(),
        output=sha256(b"".join(b for _, b in jobs)).hexdigest(),
        sources={n: digest(Path("src") / f) for n, f in zip(COMMANDS, SOURCES)},
    )
    try:
        await asyncio.gather(*(w.boot() for w in group))
        start = time.monotonic()
        due = 0
        count = 0
        marks = iter(
            t
            for t in [60, 300, 600, 900, 1800, 3600, 6 * 3600, 12 * 3600, 86400]
            if t <= seconds
        )
        mark = next(marks, None)
        while True:
            now = time.monotonic()
            await asyncio.gather(*(w.ask(*jobs[count % len(jobs)]) for w in group))
            count += 1
            elapsed = time.monotonic() - start
            if (
                count == 1
                or elapsed >= due
                or elapsed >= seconds
                or (mark and elapsed >= mark)
            ):
                row = dict(
                    seconds=round(elapsed, 3),
                    roundsPerWorker=count,
                    rssKiB={w.name: w.rss() for w in group},
                )
                data["checkpoints"].append(row)
                data["complete"] = elapsed >= seconds
                save(target, data)
                if mark and elapsed >= mark:
                    save(target.with_name(f"endurance-{mark}.json"), data)
                    print(mark, row, flush=True)
                    mark = next(marks, None)
                if data["complete"]:
                    break
                due = elapsed + (15 if elapsed < 900 else 300)
            await asyncio.sleep(max(0, interval - (time.monotonic() - now)))
    except Exception as exc:
        data["failure"] = type(exc).__name__
        save(target, data)
        raise
    finally:
        await asyncio.gather(*(w.stop() for w in group))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seconds", type=int, default=86400)
    cli.add_argument("--interval", type=float, default=0.25)
    cli.add_argument("--out", type=Path, default=Path("build/endurance.json"))
    args = cli.parse_args()
    if args.seconds < 1 or args.interval < 0:
        cli.error("invalid duration or interval")
    asyncio.run(main(args.seconds, args.interval, args.out))
