# Dispatch under load

**[Read the extended experiments](extended.md)** for the 16.8-million-cell map, Docker limits, ARM64, TCP, 25× bursts and longer stability check. The tables below preserve the original local runs.

**23 December 2026 · Shared Linux x86-64 machine · Seven implementations**

The clearest result was about memory. The same JavaScript worker, reading the same 2.5 million events, went from failing all three 128 MiB tests to passing all three 64 MiB tests after changing how it wrote its output. All seven implementations also recovered after the harness closed their database connections.

This report describes the tested source and runtime versions. It keeps languages in alphabetical order. Times include machine noise. Recreate these tables with `python3 -m bench.tables` or inspect [the underlying files](../results/).

## 1 · Correctness and routing

Each engine passed 800 randomized route queries and 91,020 synthetic event records, in addition to a fixed input covering blocked roads, a reopened cell, equal endpoints and a filtered path. A separate binary-heap solver checked the routes. The larger measured map contained 4,194,304 cells, and every worker returned **11,988 and 11,989** for the two trips. A result is a travel cost, not a hop count.

Times are the median per fresh process. City uses six trips and ten launches. Region uses two trips and three launches. Ranges show minimum and maximum wall time in ms. CPU time and peak memory are separate medians. These maps differ in both size and trip count.

| Language | City, ms | City range | Region, ms | Region range | Region CPU, ms | Region MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 29.93 | 13–62 | 598.88 | 550–1,247 | 598.72 | 8.78 |
| C++ | 25.26 | 17–62 | 832.70 | 623–1,387 | 826.89 | 9.68 |
| Go | 41.08 | 26–101 | 703.88 | 676–1,350 | 681.86 | 14.38 |
| Java | 227.40 | 137–642 | 1,694.61 | 772–3,155 | 1,692.11 | 51.07 |
| JavaScript | 318.08 | 206–1,060 | 2,075.43 | 1,483–2,926 | 2,070.76 | 57.72 |
| Python | 653.40 | 458–1,462 | 16,269.24 | 7,203–31,253 | 16,232.65 | 14.25 |
| Rust | 39.87 | 19–163 | 549.87 | 250–551 | 549.53 | 9.21 |

The wide ranges matter. For instance, Python needed roughly 7 to 31 seconds across three launches on exactly the same regional input. Small timing differences on this machine are poor evidence for a general speed claim.

## 2 · Log replay

The same stream parser filters paths and tracks incidents for each tenant. The 200,000-row input distributes requests across 4,096 tenants. The million-row run sends at least 99% of events to eight tenants. The next two files use 262,144 possible tenants. The first three columns are medians over 10, 3 and 3 runs. The **40 million row** file is **1,321,680,851 bytes** and has only one observation per implementation.

| Language | 200k, ms | 1M skewed, ms | 2.5M, ms | 40M, s | 40M CPU, s | 40M MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 36.64 | 102.44 | 1,772.46 | 22.26 | 21.93 | 19.16 |
| C++ | 123.61 | 288.36 | 4,012.95 | 31.31 | 30.65 | 13.50 |
| Go | 34.40 | 156.79 | 1,977.99 | 22.79 | 21.75 | 20.01 |
| Java | 675.58 | 1,436.56 | 4,343.24 | 47.80 | 46.48 | 76.49 |
| JavaScript | 304.04 | 370.81 | 5,541.33 | 31.68 | 31.21 | 162.63 |
| Python | 636.81 | 1,218.56 | 13,729.18 | 262.09 | 257.02 | 52.25 |
| Rust | 51.10 | 155.81 | 1,363.70 | 23.32 | 23.14 | 13.07 |

The large file contains 16 times as many events as the 2.5 million row file. The number of possible tenants stays fixed. Each engine consumes the input incrementally, so the full file does not need to fit in memory. The verifier checks every output field against the generated reference. The large input is a capacity and correctness check. A single pass gives no estimate of repeatability.

## 3 · Memory pressure

Each unrestricted figure is the median peak resident memory in MiB. The 64 and 128 columns count successful completions in three trials at each threshold. The monitor samples peak RSS and terminates a worker after observing a crossing. No timing result from an interrupted run contributes to a median.

| Language | MiB | 64 | 128 | Follow-up MiB | 64 | 128 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 18.05 | 3/3 | 3/3 | — | — | — |
| C++ | 13.50 | 3/3 | 3/3 | — | — | — |
| Go | 20.01 | 3/3 | 3/3 | — | — | — |
| Java | 75.25 | 0/3 | 3/3 | 61.19 | 3/3 | 3/3 |
| JavaScript | 160.11 | 0/3 | 0/3 | 57.55 | 3/3 | 3/3 |
| Python | 52.12 | 3/3 | 3/3 | — | — | — |
| Rust | 13.09 | 3/3 | 3/3 | — | — | — |

- JavaScript originally built a long output string and converted it to a buffer. The [follow-up](../variants/bounded.patch) encodes decimal fields directly in 64 KiB blocks. Unrestricted median peak RSS fell by **about 64%**. The change includes both decimal formatting and buffering. These runs do not isolate the effect of either one alone.
- Java initially crossed 64 MiB on three runs. A 16 MiB initial heap, 32 MiB maximum heap and Serial GC brought all three repeats under the threshold. Two runtime choices changed together. Some measurements sat close to the threshold, so there is little spare room.
- All 18 follow-up runs produced the same bytes as the reference. The nine baseline crossings remain in [the original results](../results/batch.json). Dashes mean no follow-up was run.

## 4 · Worker scaling and restart

The first three columns are median wall times for the same 48 verified trips distributed across independent, warmed processes on separate logical CPUs. Each pool width ran three times. Each restart includes a forced kill and one verified trip from a fresh worker.

| Language | 1 worker, ms | 2 workers, ms | 4 workers, ms | Restart, ms | Verified in 20 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Blood | 28.7 | 161.6 | 31.3 | 44.6 | 10,822 |
| C++ | 197.6 | 157.6 | 83.6 | 17.8 | 39,476 |
| Go | 57.2 | 48.6 | 106.6 | 70.3 | 2,644 |
| Java | 113.9 | 41.2 | 86.1 | 198.7 | 9,705 |
| JavaScript | 121.9 | 334.2 | 378.1 | 2,363.9 | 5,750 |
| Python | 1,275.9 | 1,246.1 | 1,058.9 | 289.0 | 1,823 |
| Rust | 53.2 | 24.5 | 46.5 | 29.0 | 27,917 |

Four processes did not consistently reduce total time. These are short jobs. Dispatch costs, scheduling and CPU contention are inside the measurement. Continuous replay checked **98,137 additional routes** across seven 20-second runs. That window cannot establish long-term memory stability.

## 5 · HTTP, database and recovery

One shared HTTP gateway and PostgreSQL 17.12 instance served the same protocol. Each deployment used two worker processes. Each request that succeeded had to match both the independent route result and the database row. Cells show correct responses divided by scheduled requests.

| Language | Steady | Burst | Delay | Drop | Recovery | Commits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood | 60/60 | 90/600 | 60/60 | 58/60 | 60/60 | 328 |
| C++ | 60/60 | 131/600 | 60/60 | 58/60 | 60/60 | 369 |
| Go | 60/60 | 289/600 | 60/60 | 58/60 | 60/60 | 527 |
| Java | 60/60 | 58/600 | 60/60 | 58/60 | 60/60 | 296 |
| JavaScript | 60/60 | 72/600 | 60/60 | 58/60 | 60/60 | 310 |
| Python | 60/60 | 85/600 | 60/60 | 58/60 | 60/60 | 323 |
| Rust | 60/60 | 349/600 | 60/60 | 58/60 | 60/60 | 587 |

- Ordinary traffic produced 420 correct responses out of 420. Under a tenfold burst, 1,074 out of 4,200 requests completed successfully. Of those, 155 finished within 100 ms of their scheduled arrival. The gateway rejected 3,126 requests when its queue filled.
- With an added 50 ms database delay, 420 requests succeeded but only 118 met the 100 ms target. Success counts alone would miss that slowdown.
- Closing both database connections forced two rejected requests in each deployment. All 420 recovery requests succeeded. In total, 2,740 successful responses matched 2,740 committed records.
- The client was sometimes late by more than a second during the burst. Client and gateway shared an event loop, so this is evidence of overload in the complete system. The experiment cannot establish the maximum request rate of a language or a web framework.

## 6 · Launch, artifacts and one-line edits

Launch is the median time for the process to start, complete a handshake and exit. KiB measures the executable, class file or script. The first build clears that file but retains any toolchain caches. The edit experiment changed the failure threshold three times in private copies and checked the value immediately below and at each cutoff. Edit times are medians. Interpreted entries have no separate build step.

| Language | Launch, ms | KiB | First build, ms | Edit build, ms | Edit + check, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Blood | 1.42 | 133.10 | 1,087.2 | 4,381.0 | 4,390.8 |
| C++ | 7.46 | 18.36 | 2,526.1 | 3,516.1 | 3,529.9 |
| Go | 3.35 | 1,416.18 | 811.5 | 909.6 | 920.9 |
| Java | 117.29 | 3.01 | 3,744.8 | 3,016.2 | 3,181.4 |
| JavaScript | 250.48 | 2.66 | — | — | 253.6 |
| Python | 42.16 | 2.30 | — | — | 33.2 |
| Rust | 2.51 | 402.50 | 1,643.1 | 2,528.8 | 2,531.1 |

The edit and test measurements capture machine waiting time only. They do not measure how long a developer would take to understand, implement or maintain a change.

## Coverage and limits

| Aspect | Evidence and boundary |
|---|---|
| CPU, memory, startup, file I/O, strings and data processing | Process timing, RSS, path filtering and full output checks. The file cache was uncontrolled. |
| Concurrency, parallelism and scaling | Pools up to eight logical CPUs, including 16 processes sharing eight. No claim about native thread schedulers. |
| Networking, API and database | Loopback HTTP, JSON and actual PostgreSQL joins and transactions. The shared gateway is part of the result. |
| Reliability and resource pressure | Sampled process thresholds from 32 MiB through 1 GiB, Docker limits, traffic spikes, connection loss, database delay and forced process restart. |
| Long-running stability | 20-second baseline and a 20-minute mixed checkpoint. The 24-hour target remains unverified. |
| Compilation, deployment and development | Repeat builds, rule edits, boundary tests, executable and container sizes. No human productivity study. |
| Energy and cloud cost | No energy counters or itemized cloud charges were available. CPU seconds are recorded separately. No energy or price was inferred. |
| Hardware | The baseline used one shared x86-64 VM. The extension also used native x86-64 and ARM64 Linux runners. Physical host isolation remains unverified. |

[Read the complete protocol](method.md) · [Inspect raw evidence](../results/) · [Open the viewer locally](../README.md#inspect-the-results)
