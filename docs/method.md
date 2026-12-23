# Experiment 01 · Dispatch

Seven workers solve the same two jobs. The suite includes optimized implementations only. Language names identify the exact toolchain and program in [the run manifest](../results/batch.json). Each source file has a recorded SHA-256 digest.

## Reproduction

Use 64-bit Linux with Python 3.11+, a C compiler, a C++20 compiler, Go 1.22+, Rust, JDK 21, Node.js and the [Blood toolchain](https://github.com/anomalyco/blood/releases/tag/v0.0.19) with Clang 16+. The run used Blood 0.0.19 and Clang 19. Use a real JDK for javac. Git, patch and taskset should be on PATH. The full run needs several GB of temporary storage. Batch execution uses the Python standard library.

```sh
python3 -m bench.run --verify
python3 -m bench.run --rounds 10 --heavy 3 --seed 1337
python3 -m bench.memory
python3 -m bench.large
python3 -m bench.edit
```

The first command builds the workers and exercises fixed examples plus randomized checks. The second repeats verification, creates data in build/cases, then runs 315 trials. The memory experiment requires this manifest. The large experiment creates a separate 40-million-line fixture. The edit test changes disposable source copies and asserts exact output at each new boundary. The original measurements used input prepared ahead of time with the same generator and the --reuse-input switch. This leaves generation and verification outside the timed interval.

Results are written to build/ and preserve failures. Keep them separate from the checked-in experiment. A measurement stopped for time or memory stays in the raw record. Any incorrect answer fails the run. Avoid concurrent runs that share the same scratch files.

For the network and database experiment install the packages in requirements-live.txt in a virtual environment. Run PostgreSQL locally and supply UL_DSN for a **disposable test database**. The account needs permission to create a schema. The runner creates a random private schema, uses regular tables and drops that schema in a finally block. No connection string goes in the result file.

```sh
python3 -m pip install -r requirements-live.txt
python3 -m bench.live --database --workers 4 --jobs 48 --side 72 --repeats 3 --seconds 3 --rate 20 --soak 20
```

Omitting --database runs only the worker experiments. Set --soak 86400 for a day **per implementation**. Worker counts of 8 and 16 require that many available logical CPUs. These settings are separate from the original 48-job run. A complete one-day pass across seven languages requires at least seven days when run sequentially.

## The two jobs

Workers read ASCII commands from standard input and respond with newline-separated records followed by a line containing a single period. Each worker can handle multiple independent jobs in a process. P only returns the terminator. The harness supplies well-formed inputs with nonnegative numbers and one space between fields. These programs are internal benchmarking tools. Do not expose the worker protocol to untrusted input.

### R · Route planning

```text
R side seed trips
start goal changed_cell new_cost
```

There is one edit line per trip. Cell IDs are zero-based, in row order. Starting from the supplied seed, advance x = (48271 × x) mod 2147483647 once per cell. Its entry cost is (x mod 11) mod 10. A zero blocks entry. Before each search apply the edit. Later searches retain it. Movement is up, down, left or right. The start costs zero. A blocked endpoint or an unreachable destination returns -1, including a blocked start equal to the goal.

All workers use a padded grid with a blocked border and ten rotating queues for integer costs 1–9. A cell has the same entry cost from each neighbour. Its first discovery from a settled predecessor therefore gives the smallest possible cost. Marking it at discovery eliminates the need for a full distance table. The reference uses a binary heap, explicit boundary checks and a separate distance array. It operates on the unpadded grid. Changing the weight rule would require rechecking this optimization.

The measured maps use opposite-corner trips with alternating edits to the center. The edited cell need not lie on the shortest path. The tests also include small maps and random updates, which can close endpoints. The viewer reconstructs one valid shortest path for the first 384 × 384 job and checks the cost before drawing.

### T · Incident replay

```text
T tenants rows
tenant_id milliseconds status_code path
```

Only paths beginning with /dispatch/ count. An unrelated path leaves the previous streak untouched. A duration of 250 ms or more, or a status of 500 or more, counts as one incident. For each active tenant, emit its ID, count, total duration, maximum duration, incident count and longest consecutive incident streak. Sort by numeric ID. All workers use indexed storage and read the input incrementally. The reference tracks the ordinal of the last success per tenant to derive the current streak. Verification compares the full canonical output, including row order and final newline.

| Input | Amount | Distribution |
|---|---:|---|
| City | 384² cells × 6 trips | Opposite corners |
| Region | 2,048² cells × 2 trips | Opposite corners |
| Events | 200,000 rows | 4,096 tenants |
| Hotspot | 1,000,000 rows | At least 99% drawn from eight of 4,096 tenants |
| Flood | 2,500,000 rows | 262,144 tenants |
| Large replay | 40,000,000 rows | 262,144 tenants |

Input size and distribution change together in some cases. Differences cannot be assigned to just one factor.

## Timing and resources

- One fresh process per trial. A small C launcher measures wall time from immediately before fork through child exit and CPU time from wait4. This includes startup, computation, file reads and output writes. The handshake includes process exit. It is an approximation of startup overhead. The page cache is uncontrolled.
- Peak RSS is the kernel's process high-water mark in KiB. The pressure experiment additionally polls VmHWM roughly every 2 ms and stops a process above its threshold. The final wait4 value also counts. Polling introduces delay. An RSS crossing is distinct from a kernel-enforced container out-of-memory event.
- The order within each case rotates by seeded shuffle. Startup, city and events have ten independent launches each. Region, flood, hotspot and both RSS thresholds have three. The largest replay is a single pass. Chart dots are individual samples. Medians exclude unsuccessful runs. Always check the spread.
- Compile measurements remove the output artifact and then run the same command twice. The language-specific toolchain caches can persist. The edit experiment uses a fresh source tree, primes it at 250 ms, then applies three unique rule changes. Test time includes launching the edited worker. No time is assigned to human productivity.
- Only the standalone executable, class or script is counted as artifact size in the original study. Runtime installations, shared libraries, full container sizes and dependency downloads are outside this boundary.
- Optionally set UL_ENERGY_UJ to a readable Linux package energy counter in microjoules. Batch samples record the difference as packageJ when it is nonnegative. Use exclusive hardware and short trials to avoid wraparound. This is package energy for the whole interval, not process energy. The host used here exposed no counter or itemized cloud billing.

## Live service

The driver sends 48 deterministic 72 × 72 single-trip jobs, seeds 1147 through 1194, to warmed worker pools. Each worker receives eight warm-up jobs before the experiment. The runner distributes requests in stripes and rotates pool widths across three rounds. Reported times cover the entire set, including pipe traffic and verification. Forced restart measures kill, process exit, launch, handshake and one checked route. Continuous replay checks every response and samples resident memory about once per second.

The HTTP experiment uses one shared Python aiohttp client and gateway on loopback with two persistent workers. POST /route sends an ID. The gateway reads a payload via a PostgreSQL join, computes the cost in the selected worker and writes one answer in the transaction. The client checks both ID and cost, then the harness compares all committed rows with the successful client responses. HTTP and database code is shared. These observations cannot isolate framework or database driver performance by language.

Each phase schedules requests for three seconds and drains outstanding work before continuing. The gateway rejects excess work with HTTP 503 at 32 outstanding requests. The phases are 20 requests/s, 200 requests/s, 20 requests/s with a 50 ms database delay, 20 requests/s after closing both connections, then 20 requests/s in recovery. The closed connections are real. The server stays online. Each affected slot reconnects and rejects its interrupted request. The driver never retries a failed request.

Each raw trace row stores HTTP status (zero for a transport failure), elapsed milliseconds from scheduled arrival, and delay before sending in milliseconds. Percentiles use nearest ranks. Response p99 includes successful requests only. Lag p99 includes every arrival. The client shares its event loop with the gateway and can fall behind. The 100 ms target is a fixed measurement cutoff for this study.

## Limits of the recorded machine

This was a shared, virtualized x86-64 Linux machine with nine logical CPUs visible. The runner pinned the batch worker to CPU 8. The follow-up probes used 7, the large run used 6, and the live process group used 0–5. Some workloads, fixture generation, builds and viewer checks overlapped. CPU affinity does not remove contention for physical CPU time, disk or memory bandwidth. Runs were noisy. The data is suitable for correctness, observed pressure and recovery findings. Hardware-independent speed claims would require a repeat on an isolated host.

## Extended experiments

[Results and boundaries](extended.md) · [Individual runs](../results/)

Build with `python3 -m bench.run --verify` and use the same source revision for all local tests. Allow temporary disk space for input, output and compiled workers. The following commands run from the repository root. Change the CPU mask for the larger map on a machine without logical CPU 7.

```sh
taskset -c 7 python3 -m bench.continent
python3 -m bench.pressure
python3 -m bench.live --workers 8 --jobs 160 --side 112 --repeats 5 --soak 0 --out build/scale8.json
python3 -m bench.transport
python3 -m bench.saturation
python3 -m bench.endurance --seconds 86400
```

- **Continent** uses the original random terrain rules and a binary-heap reference solver. Only one fresh launch per language was recorded. The benchmark checks the entire answer.
- **Pressure** uses a permutation of 2²⁰ IDs per pass with odd stride 65,537. The first delay is ID modulo 250. A 503 follows, then a filtered /dispatcher/ request and finally a slow success. The last two accepted events are both incidents. The wall oracle adds the horizontal distance, twice the gate row and the gate's excess cost. The two tests share a seeded shuffle, CPU 8 and the local RSS monitor. `tests/test_extended.py` cross-checks the wall formula against the heap solver on a smaller map.
- **Scale and transport** require eight visible logical CPUs. The TCP driver attaches an accepted loopback socket to each worker's standard streams. The same 32-job mix repeats eight times, shuffled with seed 904. There is one outstanding request per active connection. Latency samples are grouped by worker. Each retry starts after the client writes half an input. The test confirms SIGKILL and full output on a new connection. It cannot tell how much of that input the killed worker consumed.
- **Saturation** needs the live dependencies and a disposable `UL_DSN` as described above. The two-second phases use jobs from 64 maps of side 96. After a client timeout, the runner drains outstanding work before moving on. A client error has trace status zero. Each unacknowledged ID must correspond to a transport error and a correct database row. No missed reply counts as a success. The initial local run was discarded on a reconciliation error. The second complete run used the revised verifier. It overlapped other work on the shared VM. The [hosted rerun](../.github/workflows/service.yml) runs alone in its job. Both runs use the same schedule and a shared client and gateway.
- **Endurance** keeps all seven processes running simultaneously. All receive the same next job at least 250 ms after the prior round began. Synchronous rounds make this a stability test. Each checkpoint records completed round counts and current resident memory. The saved run covers the first 20 minutes of a 24-hour target. For a shorter reproduction use `--seconds 1200`. The harness writes progress to `build/endurance.json`. It never combines different processes to claim a longer run.

### Native runners and containers

The [paired workflow](../.github/workflows/native.yml) downloads a verified Blood release for each native architecture. It runs `python3 -m bench.native` followed by `python3 -m bench.quotas`. To repeat locally use Linux with Docker, the build prerequisites and outbound access for base images. The first command builds all seven, verifies them and prepares two inputs. The second expects the same compiled workers and flood input. Both are available on standard runners for public repositories. Neither workflow publishes an image.

Every Docker test uses a read-only application image, networking disabled and equal memory and memory-plus-swap limits. Docker reports the state after exit. The reported image size is Docker's Size property. Follow-up lifetimes span StartedAt to FinishedAt. All images include the worker file and its selected base. Native executables use Debian slim, Java uses Temurin, JavaScript uses Node and Python uses CPython. The evidence preserves the resolved base digests. The workflows resolve tags for new runs, so reruns may select newer runtimes. Build toolchain versions refer to programs outside Docker.

The [first paired workflow](https://github.com/sundaram2021/under-load/actions/runs/51345102913) generated `native.json`. The [second pair](https://github.com/sundaram2021/under-load/actions/runs/51345907225) generated `replica.json` and `quotas.json`. Each JSON file groups runner log records by architecture and includes the source commit, run and job IDs. The earlier setup attempt with a missing Java environment variable did not produce a complete pair and is excluded. Counts cover only the recorded pairs. The two baseline matrices each have 56 container trials. The follow-up has 126 quota trials, 42 additional baseline trials at 64 MiB, 12 modified trials at 64 MiB and 14 at 32 MiB.

### Viewer snapshots

Use `python3 -m bench.sync_viewer` after reviewing new results. The command copies each JSON file into `viewer/src/data`. Run `python3 -m unittest discover -s tests -v` to check references, sample counts, report tables and byte equality of the two directories. The [verification job](../.github/workflows/verify.yml) copies only `viewer/` into a temporary directory, installs its locked packages and tests the production build on three viewport widths.
