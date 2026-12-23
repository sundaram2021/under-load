"""Persistent workers, throughput, recovery and optional HTTP/Postgres replay.

One shared client and transport for every language. API results describe the
whole integration, never a language's own HTTP library or database driver.
"""

import argparse
import asyncio as a
import math
import os
from pathlib import Path
import random
import time
import uuid

from .fixtures import routes
from .run import COMMANDS, save, system

clock = time.monotonic


def ms(start):
    return round(1000 * (clock() - start), 3)


def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1] if values else None


class Worker:
    def __init__(self, name, cpu):
        self.name, self.cpu, self.proc = name, cpu, None

    async def boot(self):
        self.proc = await a.create_subprocess_exec(
            "taskset",
            "-c",
            str(self.cpu),
            *COMMANDS[self.name],
            stdin=a.subprocess.PIPE,
            stdout=a.subprocess.PIPE,
        )
        await self.ask(b"P\n", b".\n")

    async def ask(self, payload, expected):
        async with a.timeout(30):
            self.proc.stdin.write(payload)
            await self.proc.stdin.drain()
            answer = await self.proc.stdout.readuntil(b".\n")
            if answer != expected:
                raise RuntimeError(f"{self.name} got {answer!r}, expected {expected!r}")
            return answer

    async def stop(self):
        if self.proc and self.proc.returncode is None:
            self.proc.kill()
            await self.proc.wait()

    def rss(self):
        text = Path(f"/proc/{self.proc.pid}/status").read_text()
        return int(text.split("VmRSS:")[1].split()[0])


async def scale(workers, jobs, repeats):
    # The same ordered job set is partitioned by index at each pool width.
    async def stripe(i, team):
        for j in range(i, len(jobs), len(team)):
            await team[i].ask(*jobs[j])

    samples = []
    for rep in range(repeats):
        widths = [w for w in (1, 2, 4, 8, 16) if w <= len(workers)]
        random.Random(rep + 823).shuffle(widths)
        for w in widths:
            team = workers[:w]
            start = clock()
            await a.gather(*(stripe(i, team) for i in range(w)))
            elapsed = ms(start)
            samples.append(
                dict(workers=w, jobs=len(jobs), wallMs=elapsed, round=rep + 1)
            )
    return samples


async def soak(worker, jobs, seconds):
    start = clock()
    n, interval = 0, max(1, seconds / 120)
    samples = []
    checkpoint = start
    while (now := clock()) - start < seconds:
        if now >= checkpoint:
            samples.append([ms(start), worker.rss()])
            checkpoint = now + interval
        await worker.ask(*jobs[n % len(jobs)])
        n += 1
    samples.append([ms(start), worker.rss()])
    return dict(checked=n, elapsedMs=ms(start), rssKiBByMs=samples)


async def service(workers, jobs, cfg):
    import aiohttp
    from aiohttp import web
    import psycopg

    schema = "ul_" + uuid.uuid4().hex
    dsn = os.environ["UL_DSN"]
    # Names come only from uuid4, never the caller. All values use query parameters.
    admin = await psycopg.AsyncConnection.connect(dsn, autocommit=True)
    links = []
    runner = None
    ready = a.Queue()
    phases = []
    slow = False
    max_queue = getattr(cfg, "queue", 32)
    db_delay = getattr(cfg, "delay", 0.05)
    burst = getattr(cfg, "burst", 10)
    outstanding = 0

    async def connect():
        conn = await psycopg.AsyncConnection.connect(dsn, autocommit=True)
        await conn.execute(f"SET search_path TO {schema}, pg_catalog")
        return conn

    async def dispatch(request):
        nonlocal outstanding
        body = await request.json()
        if outstanding >= max_queue:
            return web.json_response({"error": "busy"}, status=503)
        seq = body["id"]
        job = seq % len(jobs)
        outstanding += 1
        try:
            i = await ready.get()
            try:
                db = links[i]
                async with db.transaction():
                    if slow:
                        await db.execute("SELECT pg_sleep(%s)", (db_delay,))
                    query = await db.execute(
                        "SELECT r.payload FROM routes r JOIN zones z "
                        "ON r.zone=z.id WHERE r.id=%s AND z.enabled",
                        (job,),
                    )
                    payload = (await query.fetchone())[0]
                    result = await workers[i].ask(payload, jobs[job][1])
                    cost = int(result.splitlines()[0])
                    await db.execute(
                        "INSERT INTO answers VALUES (%s, %s, %s)", (seq, job, cost)
                    )
                return web.json_response(dict(id=seq, cost=cost))
            except psycopg.OperationalError:
                await db.close()
                links[i] = await connect()
                return web.json_response({"error": "disconnected"}, status=503)
            finally:
                ready.put_nowait(i)
        finally:
            outstanding -= 1

    try:
        await admin.execute(f"CREATE SCHEMA {schema}")
        await admin.execute(f"SET search_path TO {schema}, pg_catalog")
        await admin.execute("CREATE TABLE zones(id int primary key, enabled bool)")
        await admin.execute("INSERT INTO zones VALUES (1,true)")
        await admin.execute(
            "CREATE TABLE routes(id int primary key, zone int, payload bytea)"
        )
        await admin.execute(
            "CREATE TABLE answers(id int primary key, job int, cost int)"
        )
        async with admin.cursor() as cur:
            await cur.executemany(
                "INSERT INTO routes VALUES (%s,1,%s)",
                [(i, job[0]) for i, job in enumerate(jobs)],
            )
        for i in range(len(workers)):
            links.append(await connect())
            ready.put_nowait(i)
        app = web.Application(client_max_size=2048)
        app.router.add_post("/route", dispatch)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        url = f"http://127.0.0.1:{runner.addresses[0][1]}/route"
        seq = 0
        answered = {}
        unanswered = set()
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=15),
            connector=aiohttp.TCPConnector(limit=128),
        ) as client:

            async def hit(idx, due):
                lag = ms(due)
                try:
                    async with client.post(url, json={"id": idx}) as reply:
                        raw = await reply.json()
                        if reply.status == 200:
                            job = idx % len(jobs)
                            cost = int(jobs[job][1].splitlines()[0])
                            if raw != {"id": idx, "cost": cost}:
                                raise ValueError("bad JSON response")
                            answered[idx] = (job, cost)
                        elif reply.status != 503:
                            raise ValueError(f"unexpected status {reply.status}")
                        return [reply.status, ms(due), lag]
                except (aiohttp.ClientConnectionError, TimeoutError):
                    unanswered.add(idx)
                    return [0, ms(due), lag]

            for phase, rate in [
                ("steady", cfg.rate),
                ("burst", cfg.rate * burst),
                ("slow database", cfg.rate),
                ("disconnect", cfg.rate),
                ("recovery", cfg.rate),
            ]:
                slow = phase == "slow database"
                if phase == "disconnect":
                    for conn in links:
                        await conn.close()
                start = clock()
                pending = []
                for j in range(round(rate * cfg.seconds)):
                    due = start + j / rate
                    await a.sleep(max(0, due - clock()))
                    pending.append(a.create_task(hit(seq, due)))
                    seq += 1
                results = await a.gather(*pending)
                # Client timeouts do not cancel a transaction. Drain pending
                # work before changing database conditions or checking IDs.
                async with a.timeout(120):
                    while outstanding:
                        await a.sleep(0.01)
                elapsed = max(ms(start), cfg.seconds * 1000)
                times = [v for code, v, _ in results if code == 200]
                phases.append(
                    dict(
                        phase=phase,
                        rate=rate,
                        elapsedMs=elapsed,
                        sent=len(results),
                        ok=len(times),
                        rejected=sum(r[0] == 503 for r in results),
                        p50=percentile(times, 0.5),
                        p99=percentile(times, 0.99),
                        onTime=sum(v <= 100 for v in times),
                        lag99=percentile([r[2] for r in results], 0.99),
                        trace=results,
                    )
                )
        await runner.cleanup()
        runner = None
        actual = {
            i: (j, c)
            for i, j, c in await (
                await admin.execute("SELECT id,job,cost FROM answers")
            ).fetchall()
        }
        late = sorted(unanswered.intersection(actual))
        for idx in late:
            job = idx % len(jobs)
            if actual[idx] != (job, int(jobs[job][1].splitlines()[0])):
                raise ValueError(f"incorrect unacknowledged write for request {idx}")
        if {i: v for i, v in actual.items() if i not in unanswered} != answered:
            raise ValueError("commit missing for success or present for rejection")
        return dict(
            postgres=admin.info.server_version,
            connections=len(links),
            committed=len(actual),
            unacknowledged=late,
            transportFailures=sorted(unanswered),
            phases=phases,
        )
    finally:
        if runner:
            await runner.cleanup()
        for conn in links:
            await conn.close()
        await admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        await admin.close()


async def run(cfg):
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) < cfg.workers:
        raise SystemExit("Select a worker count within the current CPU affinity.")
    jobs = [routes(cfg.side, 1147 + i, 1) for i in range(cfg.jobs)]
    output = dict(
        schema=1,
        machine=system(),
        side=cfg.side,
        seed=1147,
        jobs=cfg.jobs,
        seconds=cfg.seconds,
        languages={},
        complete=False,
    )
    for name in COMMANDS:
        row = {}
        group = [Worker(name, cpu) for cpu in cpus[: cfg.workers]]
        try:
            await a.gather(*(w.boot() for w in group))
            for job in jobs[:8]:
                await a.gather(*(w.ask(*job) for w in group))
            row["scale"] = await scale(group, jobs, cfg.repeats)
            print(name, "parallel trials", len(row["scale"]), flush=True)
            w = group[0]
            restart = clock()
            await w.stop()
            await w.boot()
            await w.ask(*jobs[0])
            row["restartMs"] = ms(restart)
            if cfg.database:
                row["http"] = await service(group[:2], jobs, cfg)
                print(name, "committed", row["http"]["committed"], flush=True)
            await a.gather(*(p.stop() for p in group[1:]))
            if cfg.soak:
                row["soak"] = await soak(w, jobs, cfg.soak)
            output["languages"][name] = row
            save(cfg.out, output)
        finally:
            await a.gather(*(p.stop() for p in group))
    output["complete"] = True
    save(cfg.out, output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, choices=[1, 2, 4, 8, 16], default=4)
    p.add_argument("--jobs", type=int, default=64)
    p.add_argument("--side", type=int, default=96)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--seconds", type=int, default=5, help="seconds per HTTP phase")
    p.add_argument("--rate", type=int, default=20)
    p.add_argument(
        "--soak", type=int, default=30, help="seconds per language, 86400 for 24h"
    )
    p.add_argument(
        "--database", action="store_true", help="use UL_DSN with schema create rights"
    )
    p.add_argument("--out", type=Path, default=Path("build/live.json"))
    cfg = p.parse_args()
    if min(cfg.jobs, cfg.side, cfg.repeats, cfg.seconds, cfg.rate) < 1 or cfg.soak < 0:
        p.error("expected positive sizes and nonnegative soak time")
    if cfg.database and not os.getenv("UL_DSN"):
        p.error("Provide UL_DSN for an isolated test database")
    a.run(run(cfg))
