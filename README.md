# Under Load

How does the same dispatch engine behave across **Blood, C++, Go, Java, JavaScript, Python and Rust** when the map changes, the log grows, memory runs short or the database connection disappears?

[Findings](docs/findings.md) · [Method and reproduction](docs/method.md) · [Measurements](results/) · [Implementations](src/) · [Viewer](viewer/)

## Experiment 01 · Dispatch

Each worker finds shortest routes on a changing weighted road grid. It also processes service logs to find the longest sequence of slow or failed dispatches for each tenant. The harness verifies every route and every output row against a separate implementation. The viewer only reads files in this repository.

| What we tested | What happened on this host |
|---|---|
| Routing | All seven returned costs of 11,988 and 11,989 on the 4,194,304-cell map. |
| Memory pressure | Nine of 315 baseline trials crossed a memory threshold. All other trials matched the reference output. |
| JavaScript output | Writing 64 KiB blocks reduced median peak memory from 160.11 to 57.55 MiB on the 2.5 million event input. |
| Java runtime | A smaller heap with Serial GC reduced median peak memory from 75.25 to 61.19 MiB on that input. |
| Database recovery | Closing two connections per deployment caused 14 rejected requests across seven runs. All 420 subsequent recovery requests succeeded. |

These observations came from a shared virtual machine. Trial times varied substantially. The HTTP client, gateway and PostgreSQL server are common to the seven experiments. The report keeps the measurements in alphabetical order and describes what each test can establish.

## Inspect the results

Use Node.js 24 and npm. No server account, database or compilers are needed to read the report.

```sh
cd viewer
npm ci
npm run dev
```

Open the local URL printed by Vite. Select a workload, change the metric and expand a language row to see each trial. The **Findings** tab explains the main observations. **Method** includes the raw JSON downloads. Run `npm run build` and `npm run preview` to inspect the production build.

## Verify or reproduce

From the repository root, check the saved evidence with Python 3.11+ and the standard library.

```sh
python3 -m unittest discover -s tests -v
```

To rebuild the seven engines on Linux, install the [toolchains](docs/method.md#reproduction), then run the following.

```sh
python3 -m bench.run --verify
python3 -m bench.run --rounds 10 --heavy 3
python3 -m bench.memory
python3 -m bench.large
python3 -m bench.edit
```

The [live service test](docs/method.md#reproduction) additionally needs PostgreSQL, aiohttp and psycopg. Local runs write into `build/`. They leave the experiment snapshots in `results/` intact.

## Evidence

| File | Contents |
|---|---|
| [batch.json](results/batch.json) | Toolchain versions, release flags, input fingerprints, all process trials and threshold failures |
| [large.json](results/large.json) | Separate 40-million-event replay |
| [tuning.json](results/tuning.json) | Controlled memory follow-ups, including the [buffer change](variants/bounded.patch) |
| [live.json](results/live.json) | Parallel batches, process restarts, continuous replay, HTTP traces and committed row counts |
| [edit.json](results/edit.json) | Build and test times after changing the incident rule |

Timing is scoped to these programs, datasets and machine. The study does not score languages. Details about deployment size, energy, cost and long-duration coverage are in [the limitations](docs/findings.md#coverage-and-limits).
