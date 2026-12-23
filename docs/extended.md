# Dispatch under heavier load

**23 December 2026 · Seven implementations · Native x86-64 and ARM64**

[Original study](findings.md) · [Source](../src/) · [Raw results](../results/) · [Reproduction](method.md#extended-experiments)

## What we learned

- **Writing results in small blocks mattered under a real memory cap.** At 64 MiB, Docker killed the original JavaScript process in all six repeat trials across the two architectures. After changing only how it wrote output, all six completed with the correct result.
- **The load generator can hide the result.** The busy local machine delivered requests far behind schedule. Running the same protocol on a separate runner moved successful burst replies from 799 to 12,365 out of 14,000. The machines, PostgreSQL versions and other activity differed. The counts describe each setup as a whole.
- **A missing reply can still mean a completed write.** The local run had two requests where the database stored the correct result and the client received no reply. Retrying such a write without checking its ID could record the work twice.
- **The routing engines agreed under forced detours.** All seven matched the reference on a map four times the area of the previous one. They also handled every opening and closing of a gate across a dividing wall.

These tables keep the same alphabetical order throughout. Values describe specific implementations and machines. The raw records include failed trials. Each time summary uses verified completions only.

## A larger map and repeated road closures

Every implementation returned **24,433 and 23,208** on a 4,096 × 4,096 weighted map. A separate solver used a binary heap. Each program ran once on CPU 7, including grid generation and two queries. A single observation cannot establish a stable speed.

The second test constructs a wall across a 128 × 128 map using 16,385 setup requests. The harness then opens a gate at a changing row and closes it again, 1,024 times. Every open trip must cross the wall at that gate. Every closed trip must return no route. The measured time includes setup. The gate column gives the median of three launches. All 21 outputs matched.

| Language | Grid ms | Grid CPU ms | Grid MiB | Gate ms |
| --- | ---: | ---: | ---: | ---: |
| Blood | 1,137.6 | 1,136.3 | 32.89 | 606.2 |
| C++ | 1,461.3 | 1,459.4 | 33.75 | 414.3 |
| Go | 3,893.1 | 3,886.0 | 50.63 | 1,442.4 |
| Java | 3,817.4 | 3,806.5 | 89.57 | 2,973.3 |
| JavaScript | 9,847.6 | 9,836.7 | 92.97 | 2,895.8 |
| Python | 70,634.0 | 67,497.0 | 38.54 | 27,477.1 |
| Rust | 1,635.9 | 1,635.7 | 33.24 | 332.2 |

## One million active tenants

The original 40-million-event replay spread input across 262,144 possible tenants. The new input increases the state held at once. It touches **1,048,576 distinct IDs** four times each in a different order. One near-match path per ID must be filtered out. The remaining three events produce one success and two consecutive failures. The verifier checks every output row, including each ID's total delay and longest failure streak.

Peak memory comes from the unrestricted trial. Each adjacent column is one sampled memory test in MiB on this input. “Limit” means the memory monitor observed a crossing. The result gives a range, with no claim about an exact minimum.

| Language | Peak MiB | 32 | 64 | 128 | 256 | 512 | 1024 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 69.63 | Limit | Limit | OK | OK | OK | OK |
| C++ | 49.50 | Limit | OK | OK | OK | OK | OK |
| Go | 74.26 | Limit | Limit | OK | OK | OK | OK |
| Java | 137.29 | Limit | Limit | Limit | OK | OK | OK |
| JavaScript | 392.36 | Limit | Limit | Limit | Limit | OK | OK |
| Python | 189.88 | Limit | Limit | Limit | OK | OK | OK |
| Rust | 49.09 | Limit | OK | OK | OK | OK | OK |

In two separate follow-ups, the JavaScript buffer change moved the observed peak from **392.36 to 93.18 MiB**. Java with Serial GC and a 128 MiB heap moved from **137.29 to 100.14 MiB**. Both modified runs finished at the 128 MiB threshold and crossed the 64 MiB threshold. The original and modified workers emitted identical results on every successful run. Across 84 trials, including the moving wall, 64 succeeded and 20 crossed their threshold.

## Native processors and deployment

[First paired run](https://github.com/sundaram2021/under-load/actions/runs/51345102913) · [Independent repeat and quotas](https://github.com/sundaram2021/under-load/actions/runs/51345907225)

Each pair used two standard Linux runners, with native binaries for the selected processor. Both pairs passed 84 fresh-process trials each. The table shows the first pair's medians in ms for six city routes and a 2.5-million-event log replay, three launches per case. Use the viewer to inspect the repeat. The hosts, instruction sets and some runtime versions changed together.

| Language | x64 city | x64 logs | ARM64 city | ARM64 logs |
| --- | ---: | ---: | ---: | ---: |
| Blood | 9.3 | 141.3 | 9.3 | 253.4 |
| C++ | 11.8 | 264.9 | 11.0 | 625.5 |
| Go | 12.5 | 124.8 | 14.5 | 245.6 |
| Java | 66.9 | 1,136.2 | 71.7 | 1,835.7 |
| JavaScript | 47.1 | 353.7 | 51.6 | 608.5 |
| Python | 193.7 | 1,494.4 | 347.9 | 3,075.5 |
| Rust | 10.4 | 133.0 | 10.1 | 259.7 |

### Docker limits

A separate experiment ran the log replay in a read-only container with networking disabled and swap allowance set to zero. Every run received one CPU of quota. “Image MiB” uses Docker's uncompressed image size, including the chosen base and runtime. Shared layers and download compression change actual storage and transfer costs. The base images differ by runtime. A script's file size alone leaves out most of its deployment.

| Language | x64 MiB | x64 32 | x64 64 | ARM64 MiB | ARM64 32 | ARM64 64 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 75.57 | OK | OK | 96.42 | OK | OK |
| C++ | 75.46 | OK | OK | 96.37 | OK | OK |
| Go | 76.97 | OK | OK | 97.80 | OK | OK |
| Java | 305.00 | Exit 1 | OK | 325.51 | Exit 137 | OK |
| JavaScript | 219.84 | OOM | OOM | 237.84 | OOM | OOM |
| Python | 117.92 | OOM | OK | 142.46 | OOM | OK |
| Rust | 75.78 | OK | OK | 96.68 | OK | OK |

All seven completed under 128, 256 and 512 MiB on both architectures in both paired runs. The 32 MiB column is from the follow-up. OOM means Docker explicitly reported a memory kill. At 32 MiB the x64 JVM reported an exhausted Java heap. Docker recorded exit 137 on ARM64 for Java without an OOM flag, so the cause remains open.

At 64 MiB the original JavaScript process failed in both paired runs and all six additional repeats. The [64 KiB output change](../variants/bounded.patch) passed all six follow-ups. Java passed all six additional 64 MiB tests with its default settings and all six with a 32 MiB heap and Serial GC. Docker limits cover different resources from the sampled process measurement above. The Docker replay also has fewer distinct tenants.

### CPU quotas

Each value is the median container lifetime in ms over three 512 MiB launches. The half, one and two CPU settings limit aggregate CPU time. They do not reserve physical cores. The workers handle one stream each.

| Language | x64 ½ | x64 1 | x64 2 | ARM64 ½ | ARM64 1 | ARM64 2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 1,281 | 847 | 828 | 701 | 480 | 494 |
| C++ | 1,706 | 1,118 | 1,080 | 1,103 | 683 | 678 |
| Go | 1,273 | 872 | 813 | 678 | 443 | 469 |
| Java | 2,412 | 1,375 | 1,335 | 3,535 | 1,851 | 1,812 |
| JavaScript | 2,138 | 1,254 | 1,211 | 1,687 | 981 | 922 |
| Python | 7,331 | 3,867 | 3,768 | 4,977 | 2,569 | 2,553 |
| Rust | 1,380 | 920 | 904 | 781 | 498 | 494 |

All 126 quota trials returned the correct output. Half a CPU increased the median elapsed time in every tested configuration compared with one. Moving from one to two CPUs changed each median by less than 7% in either direction. The workload offers little independent work within a stream. Docker start, input and output also contribute.

## Worker pools and interrupted jobs

Pipe trials used 160 routes per batch on 112 × 112 grids, five trials per width. TCP trials used 256 mixed batches, three trials per width. Each TCP worker received a private loopback connection via standard input and output. This excludes HTTP and PostgreSQL. The language programs do not implement their own socket servers.

All values are milliseconds. Compare widths within a transport because the inputs differ. Eight logical CPUs served the direct TCP test, with two workers per CPU at width 16. The driver kept 16 processes resident while varying how many it used. The retry column records one forced stop per language after the client sent half a telemetry job, followed by process startup, a new connection and replay of the full job.

| Language | Pipe 1 | Pipe 2 | Pipe 4 | Pipe 8 | TCP 1 | TCP 8 | TCP 16 | Retry |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 164.3 | 145.8 | 162.7 | 138.3 | 1,975.3 | 413.5 | 269.6 | 54.8 |
| C++ | 158.8 | 129.1 | 276.5 | 93.5 | 1,699.7 | 381.2 | 410.7 | 103.0 |
| Go | 298.3 | 134.5 | 139.3 | 160.9 | 1,769.2 | 537.4 | 391.5 | 107.4 |
| Java | 183.3 | 303.7 | 218.7 | 189.3 | 3,582.2 | 1,753.7 | 3,759.7 | 4,982.4 |
| JavaScript | 436.3 | 414.2 | 417.1 | 293.8 | 1,404.1 | 920.4 | 392.1 | 298.9 |
| Python | 2,964.1 | 2,866.9 | 3,544.5 | 2,449.0 | 13,682.9 | 4,497.3 | 4,511.8 | 210.9 |
| Rust | 214.6 | 224.6 | 203.7 | 228.0 | 5,356.6 | 1,234.1 | 1,519.7 | 236.4 |

All 140 pipe batches and all 63 TCP batches passed. All seven interrupted jobs replayed correctly. Extra workers sometimes increased elapsed time. The programs shared this machine with other tests, so small differences are inconclusive.

## HTTP, database and recovery

Each setup scheduled 16,240 requests across the seven implementations. In each run, the same client and gateway sent traffic to two workers with two PostgreSQL connections. Five phases scheduled 40, 1,000, 40, 40 and 40 requests per second for two seconds each. The third phase added a 250 ms database wait. The fourth closed both connections. The fifth checked recovery. Excess work received HTTP 503 when 32 requests were already outstanding.

The first five numeric columns describe the 2,000-request burst per program. The 100 ms column measures elapsed time from the scheduled arrival. Lag p99 shows how late the client started requests at the 99th percentile. Recovery covers the last 80 requests. Commits include every phase.

### Separate runner with PostgreSQL 16

[Workflow evidence](https://github.com/sundaram2021/under-load/actions/runs/51347193913) · [Full trace](../results/hosted.json)

| Language | Correct | ≤100 ms | 503 | No reply | Lag p99 ms | Recovery /80 | All commits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 1987 | 1984 | 13 | 0 | 0.9 | 80 | 2271 |
| C++ | 2000 | 2000 | 0 | 0 | 0.5 | 80 | 2284 |
| Go | 2000 | 2000 | 0 | 0 | 0.6 | 80 | 2284 |
| Java | 2000 | 2000 | 0 | 0 | 0.8 | 80 | 2284 |
| JavaScript | 2000 | 2000 | 0 | 0 | 0.7 | 80 | 2284 |
| Python | 400 | 62 | 1600 | 0 | 1.1 | 80 | 684 |
| Rust | 1978 | 1977 | 22 | 0 | 12.4 | 80 | 2262 |

The burst returned 12,365 checked answers, including 12,023 within 100 ms. The gateway rejected 1,635 requests. All 560 ordinary requests and all 560 recovery requests succeeded. Across all five phases 14,353 rows matched the checked replies. Closing both connections caused two rejected requests per implementation.

### Busy local VM with PostgreSQL 17

| Language | Correct | ≤100 ms | 503 | No reply | Lag p99 ms | Recovery /80 | All commits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 107 | 2 | 1893 | 0 | 9,644.5 | 60 | 312 |
| C++ | 140 | 0 | 1858 | 2 | 16,824.0 | 40 | 334 |
| Go | 109 | 0 | 1891 | 0 | 6,644.8 | 41 | 277 |
| Java | 107 | 0 | 1893 | 0 | 5,529.9 | 79 | 343 |
| JavaScript | 141 | 1 | 1859 | 0 | 9,430.8 | 72 | 377 |
| Python | 100 | 0 | 1900 | 0 | 7,733.1 | 48 | 294 |
| Rust | 95 | 1 | 1905 | 0 | 2,162.5 | 79 | 335 |

The client fell behind by seconds. Only 799 burst requests succeeded and four met the 100 ms cutoff. The local run produced 2,272 committed rows in total, including two valid writes without replies during the C++ configuration. Both were checked against the original request IDs and expected costs. Neither counts as a successful reply. The shared client and gateway experienced substantial delays, so this cannot establish a cause in that worker.

An earlier attempt stopped when the count of committed rows differed from the count of successful replies. It is excluded from both tables. We revised the harness to wait for outstanding work and record each missing reply by request ID before redoing all seven runs. A missing commit for a successful response, a write after a 503 or an incorrect value still fails the run.

## Stability checkpoint

The same seven worker processes stayed up for **20 minutes**, completing **4,491 checked batches each**. Each group of 32 contains 24 jobs with two routes each and eight jobs with 1,500 log events each. The driver waits for every answer before the next group of requests. Timing here measures the observation period. It cannot measure maximum throughput.

| Language | First MiB | Maximum observed MiB | Last MiB |
| --- | ---: | ---: | ---: |
| Blood | 0.77 | 0.80 | 0.80 |
| C++ | 1.70 | 1.72 | 1.72 |
| Go | 1.83 | 6.50 | 6.49 |
| Java | 39.46 | 97.19 | 97.19 |
| JavaScript | 42.38 | 50.25 | 50.25 |
| Python | 6.12 | 6.13 | 6.13 |
| Rust | 1.13 | 1.15 | 1.11 |

Memory values are sampled resident set sizes. The first sample follows the first checked batch. A rising reading could include retained objects, runtime caches or deferred cleanup. These samples do not establish a leak. The 24-hour target is still unverified.

## Remaining boundaries

The GitHub jobs used standard public runners. The local workspace and both quota runners provided no readable package energy counter. We have no physical-host isolation, electricity measurements, itemized cloud invoice or observed developer productivity data. CPU time and build latency remain separate measurements. No prices or energy figures were estimated.

Run `python3 -m bench.extended` to reproduce these tables. The viewer includes the full per-run data under **Method**.
