"""A private TCP connection per worker, with no HTTP or database in the path."""

import asyncio as a
from hashlib import sha256
import io
from pathlib import Path
import random
import socket
import time

from .run import COMMANDS, system, save
from .fixtures import routes, telemetry
from .live import ms, percentile


class Peer:
    def __init__(self, name, cpu):
        self.name, self.cpu = name, cpu
        self.proc = None
        self.writer = None

    async def boot(self):
        # Both ends are local. The child owns a blocking descriptor on fd 0/1.
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            client = socket.create_connection(listener.getsockname())
            conn, _ = listener.accept()
        with conn:
            for s in (client, conn):
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.reader, self.writer = await a.open_connection(sock=client)
            self.proc = await a.create_subprocess_exec(
                "taskset",
                "-c",
                str(self.cpu),
                *COMMANDS[self.name],
                stdin=conn,
                stdout=conn,
            )
        await self.ask(b"P\n", b".\n")

    async def ask(self, payload, answer):
        async with a.timeout(45):
            self.writer.write(payload)
            await self.writer.drain()
            result = await self.reader.readuntil(b".\n")
            if result != answer:
                raise ValueError(f"{self.name} TCP mismatch")

    async def stop(self):
        if self.proc and self.proc.returncode is None:
            self.proc.kill()
        if self.proc:
            await self.proc.wait()
        if self.writer:
            self.writer.close()
            try:
                await self.writer.wait_closed()
            except ConnectionError:
                pass


def make_jobs():
    jobs = []
    for i in range(32):
        if i % 2:
            stream = io.BytesIO()
            answer = telemetry(stream, 512, 4096, 710 + i, i % 4 == 1)
            jobs.append((stream.getvalue(), answer))
        else:
            jobs.append(routes(96, 710 + i, 2))
    return jobs


async def trial(peers, jobs):
    async def stripe(peer, index):
        lat = []
        for j in range(index, len(jobs), len(peers)):
            start = time.monotonic()
            await peer.ask(*jobs[j])
            lat.append(ms(start))
        return lat

    start = time.monotonic()
    groups = await a.gather(*(stripe(p, i) for i, p in enumerate(peers)))
    elapsed = ms(start)
    times = sum(groups, [])
    return dict(
        wallMs=elapsed,
        jobs=len(times),
        p50=percentile(times, 0.50),
        p99=percentile(times, 0.99),
        latencyMs=times,
    )


async def main():
    jobs = make_jobs() * 8
    # Prevent entire stripes receiving just grids or just logs.
    random.Random(904).shuffle(jobs)
    machine = system()
    cores = machine["cpus"][:8]
    if len(cores) != 8:
        raise SystemExit("Need eight available logical CPUs for this experiment")
    data = dict(
        machine=machine,
        cores=cores,
        complete=False,
        bytes=sum(len(x) for x, _ in jobs),
        jobs=len(jobs),
        input=sha256(b"".join(x for x, _ in jobs)).hexdigest(),
        output=sha256(b"".join(x for _, x in jobs)).hexdigest(),
        languages={},
    )
    packet = next(job for job in jobs if job[0].startswith(b"T "))
    for name in COMMANDS:
        peers = [Peer(name, cores[i % 8]) for i in range(16)]
        try:
            for i in range(0, len(peers), 4):
                await a.gather(*(p.boot() for p in peers[i : i + 4]))
            for job in (jobs[0], packet):
                await a.gather(*(p.ask(*job) for p in peers))
            row = dict(samples=[])
            for rep in range(3):
                widths = [1, 8, 16]
                random.Random(563 + rep).shuffle(widths)
                for width in widths:
                    stats = await trial(peers[:width], jobs)
                    row["samples"].append(dict(round=rep + 1, workers=width, **stats))
            first = peers[0]
            half = packet[0][: len(packet[0]) // 2]
            first.writer.write(half)
            await first.writer.drain()
            started = time.monotonic()
            await first.stop()
            if first.proc.returncode != -9:
                raise RuntimeError(f"{name} exited before forced stop")
            await first.boot()
            await first.ask(*packet)
            row.update(
                retryMs=ms(started), sentBeforeKill=len(half), retryVerified=True
            )
            print(name, len(row["samples"]), row["retryMs"], flush=True)
            data["languages"][name] = row
            data["complete"] = len(data["languages"]) == len(COMMANDS)
            save(Path("build/transport.json"), data)
        finally:
            await a.gather(*(p.stop() for p in peers))


if __name__ == "__main__":
    a.run(main())
