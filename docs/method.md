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

Omitting --database runs only the worker experiments. Set --soak 86400 for a day **per implementation**. Worker counts of 8 and 16 require that many available logical CPUs. These extended settings were not part of the recorded run. A complete one-day pass across seven languages requires at least seven days when run sequentially.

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
- Only the standalone executable, class or script is counted as artifact size. Runtime installations, shared libraries, full container sizes and dependency downloads are outside this boundary.
- Optionally set UL_ENERGY_UJ to a readable Linux package energy counter in microjoules. Batch samples record the difference as packageJ when it is nonnegative. Use exclusive hardware and short trials to avoid wraparound. This is package energy for the whole interval, not process energy. The host used here exposed no counter or itemized cloud billing.

## Live service

The driver sends 48 deterministic 72 × 72 single-trip jobs, seeds 1147 through 1194, to warmed worker pools. Each worker receives eight warm-up jobs before the experiment. The runner distributes requests in stripes and rotates pool widths across three rounds. Reported times cover the entire set, including pipe traffic and verification. Forced restart measures kill, process exit, launch, handshake and one checked route. Continuous replay checks every response and samples resident memory about once per second.

The HTTP experiment uses one shared Python aiohttp client and gateway on loopback with two persistent workers. POST /route sends an ID. The gateway reads a payload via a PostgreSQL join, computes the cost in the selected worker and writes one answer in the transaction. The client checks both ID and cost, then the harness compares all committed rows with the successful client responses. HTTP and database code is shared. These observations cannot isolate framework or database driver performance by language.

Each phase schedules requests for three seconds and drains outstanding work before continuing. The gateway rejects excess work with HTTP 503 at 32 outstanding requests. The phases are 20 requests/s, 200 requests/s, 20 requests/s with a 50 ms database delay, 20 requests/s after closing both connections, then 20 requests/s in recovery. The closed connections are real. The server stays online. Each affected slot reconnects and rejects its interrupted request. The driver never retries a failed request.

Each raw trace row stores HTTP status (zero for a transport failure), elapsed milliseconds from scheduled arrival, and delay before sending in milliseconds. Percentiles use nearest ranks. Response p99 includes successful requests only. Lag p99 includes every arrival. The client shares its event loop with the gateway and can fall behind. The 100 ms target is a fixed measurement cutoff for this study.

## Limits of the recorded machine

This was a shared, virtualized x86-64 Linux machine with nine logical CPUs visible. The runner pinned the batch worker to CPU 8. The follow-up probes used 7, the large run used 6, and the live process group used 0–5. Some workloads, fixture generation, builds and viewer checks overlapped. CPU affinity does not remove contention for physical CPU time, disk or memory bandwidth. Runs were noisy. The data is suitable for correctness, observed pressure and recovery findings. Hardware-independent speed claims would require a repeat on an isolated host.
