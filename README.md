# Under Load

How does the same dispatch engine behave across **Blood, C++, Go, Java, JavaScript, Python and Rust** when the map changes, the log grows, memory runs short or the database connection disappears?

[Stress findings](docs/extended.md) · [Original findings](docs/findings.md) · [Method and reproduction](docs/method.md) · [Measurements](results/) · [Implementations](src/) · [Viewer](viewer/)

## Experiment 01 · Dispatch

Each worker finds shortest routes on a changing weighted road grid. It also processes service logs to find the longest sequence of slow or failed dispatches for each tenant. The harness verifies every route and every output row against a separate implementation. The viewer only reads files in this repository.

### Extended experiments

[Read the full findings](docs/extended.md) · [Native and Docker runs](https://github.com/sundaram2021/under-load/actions/runs/51345907225) · [PostgreSQL run](https://github.com/sundaram2021/under-load/actions/runs/51347193913)

| Experiment | Observation |
|---|---|
| 16,777,216-cell map | All seven returned 24,433 and 23,208. All 21 moving-gate trials matched the expected detours and road closures. |
| Native processors | Both rounds on x86-64 and ARM64 passed all 168 native trials combined. |
| Docker limits | Across 306 container launches, 290 returned the expected output. The original JavaScript worker passed 0 of 6 extra 64 MiB trials. The bounded buffer passed 6 of 6. |
| 1,048,576 active tenants | A larger number of distinct IDs increased memory pressure. All seven passed the sampled 512 MiB and 1 GiB tests. |
| TCP and restarts | All seven replayed an interrupted job correctly after a forced stop. Sixteen workers shared eight logical CPUs. |
| 25× traffic burst | A separate GitHub runner returned 12,365 verified replies from 14,000 burst requests. All 560 recovery requests succeeded. The busy local client fell behind and two writes completed without a reply. |
| Stability | Each process completed 4,491 checked batches over 20 minutes. The full-day target remains open. |

### Original local experiments

| What we tested | What happened on this host |
|---|---|
| Routing | All seven returned costs of 11,988 and 11,989 on the 4,194,304-cell map. |
| Memory pressure | Nine of 315 baseline trials crossed a memory threshold. All other trials matched the reference output. |
| JavaScript output | Writing 64 KiB blocks reduced median peak memory from 160.11 to 57.55 MiB on the 2.5 million event input. |
| Java runtime | A smaller heap with Serial GC reduced median peak memory from 75.25 to 61.19 MiB on that input. |
| Database recovery | Closing two connections per deployment caused 14 rejected requests across seven runs. All 420 subsequent recovery requests succeeded. |

The original observations came from a shared virtual machine. Trial times varied substantially. The HTTP client, gateway and PostgreSQL server are common to the seven experiments. The report keeps the measurements in alphabetical order and describes what each test can establish.

## Inspect the results

Use Node.js 24 and npm. No server account, database or compilers are needed to read the report.

```sh
cd viewer
npm ci
npm run dev
```

Open the local URL printed by Vite. Select a workload, change the metric and expand a language row to see each trial. The **Findings** tab explains the main observations. **Method** includes the raw JSON downloads. Run `npm run build` and `npm run preview` to inspect the production build.

**Vercel** · Set **Root Directory** to `viewer`. The [standalone project](viewer/README.md) uses `npm ci`, `npm run build` and `dist`. It contains every measurement it needs. The repository root is only needed to run the benchmark or refresh snapshots.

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

See [the extended protocol](docs/method.md#extended-experiments) for the larger map, memory probes, Docker, native runners, TCP, PostgreSQL and stability commands. The [live service test](docs/method.md#reproduction) additionally needs PostgreSQL, aiohttp and psycopg. Local runs write into `build/`. They leave the experiment snapshots in `results/` intact.

## Evidence

| File | Contents |
|---|---|
| [continent.json](results/continent.json) · [pressure.json](results/pressure.json) | 4,096² grid, changing wall and million-tenant pressure tests |
| [native.json](results/native.json) · [replica.json](results/replica.json) · [quotas.json](results/quotas.json) | Two native and Docker pairs plus quota and tuning trials |
| [scale8.json](results/scale8.json) · [transport.json](results/transport.json) | Pinned worker pools, TCP request times and forced restarts |
| [saturation.json](results/saturation.json) · [hosted.json](results/hosted.json) | 25× burst on each host, database delay, lost replies and recovery |
| [endurance.json](results/endurance.json) | Time-stamped stability checkpoint and sampled process memory |
| [batch.json](results/batch.json) | Toolchain versions, release flags, input fingerprints, all process trials and threshold failures |
| [large.json](results/large.json) | Separate 40-million-event replay |
| [tuning.json](results/tuning.json) | Controlled memory follow-ups, including the [buffer change](variants/bounded.patch) |
| [live.json](results/live.json) | Parallel batches, process restarts, continuous replay, HTTP traces and committed row counts |
| [edit.json](results/edit.json) | Build and test times after changing the incident rule |

Timing is scoped to these programs, datasets and machines. The study does not score languages. Details about deployment size, energy, cost and long-duration coverage are in [the limitations](docs/findings.md#coverage-and-limits).
