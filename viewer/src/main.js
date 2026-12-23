import "./style.css";
import {
  siGo,
  siCplusplus,
  siOpenjdk,
  siJavascript,
  siPython,
  siRust,
  siGithub,
} from "simple-icons";
import { draw } from "./map.js";

const files = import.meta.glob("./data/*.json", {
  eager: true,
  query: "?url",
  import: "default",
});
const sources = Object.fromEntries(
  Object.entries(files).map(([k, v]) => [k.split("/").pop().split(".")[0], v]),
);
const repo = "https://github.com/sundaram2021/under-load";
const svg = (icon) =>
  `<svg width="19" height="19" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="${icon.path}"/></svg>`;
const icons = {
  Blood: { path: "M12 1C10 6 4 11 4 15a8 8 0 1 0 16 0C20 11 14 6 12 1Z" },
  "C++": siCplusplus,
  Go: siGo,
  Java: siOpenjdk,
  JavaScript: siJavascript,
  Python: siPython,
  Rust: siRust,
};
const names = Object.keys(icons);
const label = (n) => `<span class="lang">${svg(icons[n])}${n}</span>`;
const fmt = (x, d = 1) =>
  x == null ? "—" : x.toLocaleString("en-US", { maximumFractionDigits: d });
const median = (xs) => {
  const a = [...xs].sort((a, b) => a - b),
    h = Math.floor(a.length / 2);
  return a.length ? (a[h] + a[a.length - 1 - h]) / 2 : null;
};
const esc = (v) =>
  String(v)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const app = document.querySelector("#app");
const groups = [
  "Routing",
  "Log replay",
  "Memory limits",
  "Workers",
  "HTTP + database",
  "Build & startup",
  "Stress tests",
  "Containers",
  "Stability",
];
const table = (cols, rows) =>
  `<div class="scroll"><table><thead><tr>${cols.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => "<tr>" + r.map((c) => `<td>${c}</td>`).join("") + "</tr>").join("")}</tbody></table></div>`;
const switches = (items, active, action) =>
  `<div class="switch">${items.map(([id, label]) => `<button data-${action}="${id}" aria-pressed="${active === id}">${label}</button>`).join("")}</div>`;
const note = (title, content) =>
  `<aside><h3>${title}</h3><p>${content}</p></aside>`;
const intro = (title, body) => `<h2>${title}</h2><p>${body}</p>`;
const metrics = {
  wallMs: ["Elapsed time", "ms", 1],
  cpuMs: ["CPU time", "ms", 1],
  peakKiB: ["Peak RAM", "MiB", 1024],
};
const cases = {
  city: "384 × 384",
  region: "2,048 × 2,048",
  continent: "4,096 × 4,096",
  events: "200K events",
  hotspot: "1M concentrated",
  flood: "2.5M events",
  gigalog: "40M events",
  startup: "Launch",
};
let data,
  batch,
  live,
  tuning,
  selected = "city",
  metric = "wallMs",
  group = 0,
  phase = 0,
  arch = "x86_64",
  runSet = "native",
  traffic = "live",
  page = "Results";
const rows = (
  key,
  name,
  cap = 0,
  source = key === "gigalog"
    ? data.large
    : key === "continent"
      ? data.continent
      : batch,
) =>
  (source?.samples || []).filter(
    (r) => r.case === key && r.language === name && r.capMiB === cap,
  );
const valid = (rs) => rs.filter((r) => r.status === "ok");
const values = (key, n, field) =>
  valid(rows(key, n)).map((r) => r[field] / metrics[field][2]);
const get = (n) => live?.languages[n];

function chart(key) {
  const [title, unit] = metrics[metric];
  const sets = names.map((n) => values(key, n, metric));
  const max = Math.max(0.1, ...sets.flat());
  const step = 10 ** Math.floor(Math.log10(max / 4));
  const limit = Math.ceil(max / 4 / step) * 4 * step;
  const pos = (v) => (100 * v) / limit;
  return `<div class="plot" aria-label="${title}">
    <div class="row scale"><span>Language</span><div>${Array.from({ length: 5 }, (_, i) => `<span style="left:${25 * i}%">${fmt((i * limit) / 4, 2)}</span>`).join("")}</div><span>Median · ${unit}</span></div>
    ${names
      .map((n, i) => {
        const a = sets[i],
          mid = median(a),
          l = pos(Math.min(...a)),
          r = pos(Math.max(...a));
        return `<details><summary class="row">${label(n)}<div class="track">${a.length ? `<span class="range" style="left:${l}%;width:${r - l}%"></span>${a.map((v) => `<i style="left:${pos(v)}%"></i>`).join("")}<b style="left:${pos(mid)}%"></b>` : ""}</div><span class="median">${fmt(mid, 2)}<em>+</em></span></summary>
      <div class="trials"><strong>${esc(batch.builds[n].version)}</strong><br>${a.length} verified run${a.length === 1 ? "" : "s"} · ${a.map((v) => fmt(v, 3)).join(" / ")} ${unit}</div></details>`;
      })
      .join("")}
    <div class="key"><span><i></i> Individual run</span><span><b></b> Median</span><span class="hint">Open a row for every sample</span></div>
  </div>`;
}
function batchPanel() {
  const routing = group === 0;
  const opts = (
    routing
      ? ["city", "region", "continent"]
      : ["events", "hotspot", "flood", "gigalog"]
  ).filter((k) => k !== "gigalog" || data.large);
  const test = (
    selected === "gigalog"
      ? data.large
      : selected === "continent"
        ? data.continent
        : batch
  ).cases[selected];
  const detail = routing
    ? `${test.units} routes · ${fmt(test.size ** 2)} cells · road closures and reopenings`
    : `${fmt(test.units)} log lines · ${fmt(test.size)} tenants · ${fmt(test.bytes / 1e6)} MB input`;
  return `<div class="toolbar">${switches(
    opts.map((k) => [k, cases[k]]),
    selected,
    "case",
  )}
    ${switches(
      Object.entries(metrics).map(([k, v]) => [k, v[0]]),
      metric,
      "metric",
    )}</div>
    <section class="sheet"><header><div>${intro(routing ? "Shortest paths" : "Incident detection", detail)}</div>
    <span class="tag">${["gigalog", "continent"].includes(selected) ? "Single pass" : "Fresh processes"}</span></header>
    ${chart(selected)}</section>
    ${
      routing
        ? note(
            "The route check",
            `All seven engines returned the same costs on this map. The independent solver found <strong>${test.answers.map((x) => fmt(+x)).join(", ")}</strong>. Costs reflect the terrain crossed. Each trip includes one change to the map.`,
          )
        : note(
            "The replay check",
            "Each engine filters dispatch paths and reports volume, total delay, maximum delay, failures and longest failure streak for every active tenant. The verifier compares the entire output. The concentrated input directs at least 99% of events to eight tenants.",
          )
    }
    <details class="hash"><summary>Input and reference fingerprints</summary><p>SHA-256 · Input<br>${test.input}<br>Expected output<br>${test.output}</p></details>`;
}
function memoryPanel() {
  const passes = (n, c, s) => {
    const rs = rows("flood", n, c, s);
    return rs.length
      ? `<span class="badge ${valid(rs).length === rs.length ? "" : "warn"}">${valid(rs).length} / ${rs.length}</span>`
      : "—";
  };
  const peak = (n, s) =>
    fmt(median(valid(rows("flood", n, 0, s)).map((r) => r.peakKiB / 1024)), 2);
  return (
    intro(
      "Memory pressure",
      "2.5 million events · Peak memory in unrestricted trials and successful runs at each threshold.",
    ) +
    table(
      ["Language", "Peak MiB", "64 MiB", "128 MiB"],
      names.map((n) => [label(n), peak(n), passes(n, 64), passes(n, 128)]),
    ) +
    intro(
      "Follow-up runs",
      "Java used a 32 MiB heap with Serial GC. JavaScript encoded its output in 64 KiB blocks. The dataset and expected output stayed the same.",
    ) +
    table(
      ["Language", "Peak MiB", "64 MiB", "128 MiB"],
      ["Java", "JavaScript"].map((n) => [
        label(n),
        peak(n, tuning),
        passes(n, 64, tuning),
        passes(n, 128, tuning),
      ]),
    ) +
    note(
      "How to read this",
      "The monitor stops a process when it observes a peak above the threshold. This is a sampled limit on resident memory. It cannot replicate every container or operating system memory policy.",
    )
  );
}
function workerPanel() {
  const times = (team, w) =>
    median(team.scale.filter((s) => s.workers === w).map((s) => s.wallMs));
  return (
    intro(
      "Parallel route batches",
      `Median time in milliseconds for ${live.jobs} verified trips. Each worker is an independent process on its own logical CPU.`,
    ) +
    table(
      ["Language", "1 worker", "2 workers", "4 workers", "Restart, ms"],
      names
        .filter(get)
        .map((n) => [
          label(n),
          ...[1, 2, 4].map((w) => fmt(times(get(n), w), 2)),
          fmt(get(n).restartMs, 2),
        ]),
    ) +
    intro(
      "Larger pool",
      "A second run used 160 route jobs on 112 × 112 grids, with five trials per pool size. Times are medians in ms, including communication and verification.",
    ) +
    table(
      ["Language", "1 worker", "2 workers", "4 workers", "8 workers"],
      names.map((n) => [
        label(n),
        ...[1, 2, 4, 8].map((w) => fmt(times(data.scale8.languages[n], w), 2)),
      ]),
    ) +
    intro(
      "Continuous replay",
      "A short stability check. Memory readings are samples from one warmed worker. A restart includes a forced stop, relaunch, handshake and one verified route.",
    ) +
    table(
      ["Language", "Seconds", "Verified routes", "Start MiB", "End MiB"],
      names.filter(get).map((n) => {
        const s = get(n).soak,
          a = s.rssKiBByMs;
        return [
          label(n),
          fmt(s.elapsedMs / 1000),
          fmt(s.checked),
          fmt(a[0][1] / 1024),
          fmt(a.at(-1)[1] / 1024),
        ];
      }),
    )
  );
}
function servicePanel() {
  const series = data[traffic],
    get = (n) => series.languages[n],
    hard = traffic !== "live";
  const n = names.find(get);
  if (!n || !get(n).http) return "No HTTP series recorded.";
  const phases = get(n).http.phases;
  return (
    switches(
      [
        ["live", "10× burst"],
        ["saturation", "25× shared VM"],
        ["hosted", "25× separate runner"],
      ],
      traffic,
      "traffic",
    ) +
    intro(
      "HTTP and PostgreSQL",
      `Shared loopback gateway · Two workers · ${phases[phase].rate} scheduled requests/s for ${series.seconds} seconds`,
    ) +
    switches(
      phases.map((s, i) => [i, s.phase]),
      phase,
      "phase",
    ) +
    table(
      [
        "Language",
        "Correct / sent",
        "Within 100 ms",
        "503s",
        "Lost replies",
        "p99, ms",
        "Client lag p99",
      ],
      names.filter(get).map((n) => {
        const s = get(n).http.phases[phase];
        return [
          label(n),
          s.ok + " / " + s.sent,
          s.onTime,
          s.rejected,
          s.sent - s.ok - s.rejected,
          fmt(s.p99),
          fmt(s.lag99),
        ];
      }),
    ) +
    (hard
      ? note(
          "Database reconciliation",
          `Across all five phases, ${fmt(names.reduce((a, n) => a + get(n).http.committed, 0))} rows were committed, including ${fmt(names.reduce((a, n) => a + get(n).http.unacknowledged.length, 0))} writes without a reply. Each stored ID and route cost was checked. Client timeouts and connection errors count as lost replies.`,
        )
      : "") +
    note(
      "Shared hardware affected the client",
      "Times start when the request was scheduled. Client lag is the delay before it was sent. Some requests started late, so these results describe this entire setup. They cannot establish a language’s server capacity.",
    ) +
    note(
      "What failed",
      `The burst raises scheduled traffic ${hard ? "25×" : "10×"}. The next phase adds ${hard ? 250 : 50} ms to each database transaction. We then close both connections and reconnect each slot after a failed request. The last phase resumes the usual traffic rate.`,
    )
  );
}
function buildPanel() {
  return (
    intro(
      "Process startup",
      "From launching the worker to its exit after one handshake. Includes runtime initialization.",
    ) +
    chart("startup") +
    intro(
      "Build measurements",
      "The first build begins without the final output file. The second repeats the same command. Toolchain caches can persist.",
    ) +
    table(
      ["Language", "First build, ms", "Repeat, ms", "Artifact, KiB"],
      names.map((n) => {
        const b = batch.builds[n];
        return [
          label(n),
          fmt(b.buildMs[0]),
          fmt(b.buildMs[1]),
          fmt(b.bytes / 1024, 2),
        ];
      }),
    ) +
    intro(
      "One rule change",
      "Median of three edits to the failure threshold. Each run checks the two boundary cases in a new process.",
    ) +
    table(
      ["Language", "Rebuild, ms", "Build and check, ms"],
      names.map((n) => {
        const a = data.edit.changes.filter(
          (r) => r.language === n && r.cutoff !== 250,
        );
        return [
          label(n),
          fmt(median(a.map((r) => r.buildMs).filter((x) => x != null)), 2),
          fmt(median(a.map((r) => r.buildAndTestMs)), 2),
        ];
      }),
    ) +
    note(
      "Artifact boundaries",
      "Native executable, Java class file or script only. A dash indicates no separate compilation. Installed runtimes and system libraries are excluded.",
    )
  );
}

function stressPanel() {
  const d = data.pressure,
    caps = d.limits.filter(Boolean);
  const sample = (n, c, v) =>
    d.samples.find(
      (s) =>
        s.case === "tenants" &&
        s.language === n &&
        s.capMiB === c &&
        s.variant === v,
    );
  const mark = (s) =>
    s.status === "ok"
      ? '<span class="badge">OK</span>'
      : '<span class="badge warn">Limit</span>';
  const grid = (languages, v) =>
    table(
      ["Language", "Peak MiB", ...caps.map((c) => c + " MiB")],
      languages.map((n) => [
        label(n),
        fmt(sample(n, 0, v).peakKiB / 1024, 2),
        ...caps.map((c) => mark(sample(n, c, v))),
      ]),
    );
  return (
    intro(
      "One million active tenants",
      "Four passes over 1,048,576 IDs. The output includes every ID. Each threshold was tried once. Peak memory comes from the separate unrestricted run.",
    ) +
    grid(names, "base") +
    intro(
      "Same job with two changes",
      "Java used a 128 MiB heap with Serial GC. JavaScript wrote output in 64 KiB blocks. Each change was tested separately.",
    ) +
    grid(Object.keys(d.variants).sort(), "tuned") +
    note(
      "What a limit means",
      "The sampled process memory crossed the indicated threshold. The Containers tab shows separate tests with kernel-enforced memory limits.",
    ) +
    intro(
      "A gate opens and closes 1,024 times",
      "A wall divides a 128 × 128 grid. A moving gate forces detours of different lengths. Closing it must return no route. Three launches include the edits that build the wall.",
    ) +
    table(
      [
        "Language",
        "Correct runs",
        "Median time, ms",
        "Median CPU, ms",
        "Median peak, MiB",
      ],
      names.map((n) => {
        const rs = d.samples.filter(
          (s) => s.case === "barrier" && s.language === n,
        );
        return [
          label(n),
          valid(rs).length + " / " + rs.length,
          ...Object.entries(metrics).map(([k, v]) =>
            fmt(median(valid(rs).map((s) => s[k] / v[2])), 2),
          ),
        ];
      }),
    )
  );
}
const archOptions = [
  ["x86_64", "x86-64"],
  ["aarch64", "ARM64"],
];
function nativePanel() {
  const d = data[runSet].runners[arch],
    quota = data.quotas.runners[arch];
  const mark = (s) =>
    s.ok
      ? '<span class="badge">OK</span>'
      : `<span class="badge warn">${s.oom ? "OOM" : "Exit " + s.exit}</span>`;
  const count = (l) =>
    l ? l.limits.filter((s) => s.mib === 64 && s.ok).length + " / 3" : "—";
  return (
    '<div class="toolbar">' +
    switches(archOptions, arch, "arch") +
    switches(
      [
        ["native", "First run"],
        ["replica", "Repeat"],
      ],
      runSet,
      "runset",
    ) +
    "</div>" +
    intro(
      "Native Linux runs",
      "Three fresh launches per case on the selected runner. The two runs used separate machines. The 32 MiB check, CPU quotas and tuning results below come from the follow-up and stay fixed.",
    ) +
    table(
      ["Language", "City, ms", "2.5M events, ms", "Toolchain"],
      names.map((n) => {
        const r = d.languages[n];
        return [
          label(n),
          ...["city", "flood"].map((k) =>
            fmt(
              median(
                r.samples
                  .filter((s) => s.case === k && s.status === "ok")
                  .map((s) => s.wallMs),
              ),
              2,
            ),
          ),
          esc(r.build.version),
        ];
      }),
    ) +
    intro(
      "Docker under memory limits",
      "One CPU, no network and a read-only filesystem. Each run processes 2.5 million events. OOM means Docker reported an out-of-memory kill. Image size includes the selected base and runtime.",
    ) +
    table(
      [
        "Language",
        "Image MiB",
        "32 MiB",
        "64 MiB",
        "128 MiB",
        "256 MiB",
        "512 MiB",
      ],
      names.map((n) => {
        const r = d.languages[n].container;
        return [
          label(n),
          fmt(r.imageBytes / 1048576, 2),
          mark(quota.languages[n].limits.find((s) => s.mib === 32)),
          ...r.limits.map(mark),
        ];
      }),
    ) +
    intro(
      "CPU quotas and repeat trials",
      "Median container runtime in milliseconds across three launches with 512 MiB available. The last two columns count correct launches in separate 64 MiB trials with one CPU.",
    ) +
    table(
      ["Language", "½ CPU", "1 CPU", "2 CPUs", "64 MiB", "64 MiB tuned"],
      names.map((n) => {
        const r = quota.languages[n];
        return [
          label(n),
          ...[0.5, 1, 2].map((c) =>
            fmt(
              median(
                r.limits
                  .filter((s) => s.cpus === c && s.mib === 512 && s.ok)
                  .map((s) => s.wallMs),
              ),
            ),
          ),
          count(r),
          count(quota.variants[n]),
        ];
      }),
    ) +
    note(
      "Reproduce these tests",
      `The follow-up used a 32 MiB Java heap with Serial GC and the bounded JavaScript buffer. A dash means no variant was tested. <a href="${repo}/actions/runs/${d.run}">Native run ↗</a> · <a href="${repo}/actions/runs/${quota.run}">Quota run ↗</a>`,
    )
  );
}
function stabilityPanel() {
  const d = data.endurance,
    pts = d.checkpoints,
    last = pts.at(-1);
  const max = Math.max(...pts.flatMap((p) => Object.values(p.rssKiB))) / 1024;
  function trace(n) {
    const samples = pts.map((p) => p.rssKiB[n] / 1024);
    const line = samples
      .map(
        (y, i) =>
          `${(pts[i].seconds / last.seconds) * 230},${32 - (30 * y) / max}`,
      )
      .join(" ");
    return [
      label(n),
      fmt(samples[0], 2),
      `<svg class="trend" role="img" aria-label="${n} memory over time, 0 to ${fmt(max, 2)} MiB" viewBox="0 0 230 35"><path d="M0 32H230" stroke="#d2ded8"/><polyline points="${line}" fill="none" stroke="currentColor" stroke-width="2"/></svg>`,
      fmt(Math.max(...samples), 2),
      fmt(samples.at(-1), 2),
    ];
  }
  return (
    intro(
      `${fmt(last.seconds / 60)} minutes in the same processes`,
      `${fmt(last.roundsPerWorker)} checked batches per language. The seven workers stay in sync, alternating route and log jobs. All memory traces use the same scale, from 0 to ${fmt(max, 2)} MiB.`,
    ) +
    table(
      [
        "Language",
        "Start MiB",
        "Resident memory",
        "Max sampled MiB",
        "End MiB",
      ],
      names.map(trace),
    ) +
    note(
      "Observation window",
      d.complete
        ? "The recorded stability run reached its target."
        : "This is a saved checkpoint of a 24-hour target. It covers only the interval shown. A rise in sampled memory alone cannot establish a leak.",
    ) +
    intro(
      "Direct TCP and a forced restart",
      "Each process receives mixed jobs on a loopback TCP connection. The table shows median batch times for 256 jobs. The 16-process run shares eight logical CPUs. The final column includes a forced stop after sending half a job, a new connection and a verified replay.",
    ) +
    table(
      [
        "Language",
        "1 process, ms",
        "8 processes, ms",
        "16 processes, ms",
        "Retry, ms",
      ],
      names.map((n) => {
        const r = data.transport.languages[n];
        return [
          label(n),
          ...[1, 8, 16].map((w) =>
            fmt(
              median(
                r.samples.filter((s) => s.workers === w).map((s) => s.wallMs),
              ),
            ),
          ),
          fmt(r.retryMs, 2),
        ];
      }),
    )
  );
}

function renderPanel() {
  document.querySelector("#panel").innerHTML = [
    batchPanel,
    batchPanel,
    memoryPanel,
    workerPanel,
    servicePanel,
    buildPanel,
    stressPanel,
    nativePanel,
    stabilityPanel,
  ][group]();
}
function findings() {
  const all = names.map(get);
  const phases = all.map((r) => r.http.phases);
  const total = (i, k) => phases.reduce((sum, r) => sum + r[i][k], 0);
  const large = data.large
    ? fmt(valid(data.large.samples).length) +
      " verified passes over 40 million log records."
    : "";
  const mem = (n, s) =>
    fmt(median(valid(rows("flood", n, 0, s)).map((r) => r.peakKiB / 1024)), 2);
  const hot = all.reduce((sum, row) => sum + row.soak.checked, 0);
  return (
    intro(
      "What changed under load",
      "These findings describe the recorded programs and machines. All tables follow alphabetical order.",
    ) +
    note(
      "The answers stayed consistent",
      "All seven workers matched the independent solver on the 4,194,304-cell map. Both the small and large routing runs produced identical answers across implementations. " +
        large,
    ) +
    note(
      "Output buffering changed the memory result",
      "On the 2.5 million event replay, JavaScript used " +
        mem("JavaScript", batch) +
        " MiB at peak in the median unrestricted run. Writing 64 KiB blocks reduced that to " +
        mem("JavaScript", tuning) +
        " MiB. Java moved from " +
        mem("Java", batch) +
        " to " +
        mem("Java", tuning) +
        " MiB after changing the heap and collector. Both follow-ups passed all three 64 MiB trials.",
    ) +
    note(
      "A correct answer can still arrive late",
      "All " +
        total(0, "sent") +
        " ordinary requests succeeded. During the tenfold burst, " +
        fmt(total(1, "ok")) +
        " of " +
        fmt(total(1, "sent")) +
        " succeeded. Only " +
        total(1, "onTime") +
        " met the 100 ms target. The shared gateway rejected excess work. Delays at the load generator also affected the recorded times.",
    ) +
    note(
      "The connection pool recovered",
      "Closing the database connections produced " +
        total(3, "rejected") +
        " rejected requests across seven runs. All " +
        total(4, "sent") +
        " recovery requests succeeded. Each successful response was matched with its stored row.",
    ) +
    note(
      "Repeated work and recovery",
      "The workers verified " +
        fmt(hot) +
        " more routes across seven 20-second runs. A separate mixed run reached " +
        fmt(data.endurance.checkpoints.at(-1).seconds / 60) +
        " minutes with the same seven processes. All seven also replayed the interrupted TCP job correctly after a forced stop.",
    ) +
    note(
      "The larger map",
      `Each engine returned ${data.continent.cases.continent.answers.map((x) => fmt(+x)).join(" and ")} on 16,777,216 cells. In the moving-gate test all 21 runs correctly handled both a detour and a fully blocked road.`,
    ) +
    note(
      "Two processor architectures",
      `Both native runners verified all route and log outputs. Docker reported an out-of-memory kill at 64 MiB for the original JavaScript worker on each architecture. With 64 KiB output blocks, ${fmt(Object.values(data.quotas.runners).reduce((a, r) => a + r.variants.JavaScript.limits.filter((s) => s.ok).length, 0))} of six repeat trials finished correctly.`,
    ) +
    note(
      "A heavier burst",
      `The local client scheduled 1,000 requests per second for two seconds per language. Of 14,000 attempts, ${fmt(names.reduce((a, n) => a + data.saturation.languages[n].http.phases[1].ok, 0))} returned the verified answer. The separate GitHub runner returned ${fmt(names.reduce((a, n) => a + data.hosted.languages[n].http.phases[1].ok, 0))}. Client delay and the shared gateway affected both measurements.`,
    )
  );
}

function methods() {
  return (
    intro(
      "How the study works",
      "One project, seven implementations and independent checks for each task.",
    ) +
    note(
      "01   /   Routes",
      "Every cell charges one to nine units to enter, or blocks access. All workers use ten rotating distance buckets. A Python solver checks generated maps with a binary heap. The moving-gate test checks the exact distance required by each detour.",
    ) +
    note(
      "02   /   Events",
      "Only /dispatch/ paths count. An event fails at 250 ms or above, or at status 500 or above. The baseline verifier tracks the last successful event. The million-tenant input uses a known sequence per ID.",
    ) +
    note(
      "03   /   Measurements",
      "The Linux runner rotates the order of fresh processes. Times include file input and output. Dots show individual observations. The middle observation, or the mean of the middle two, is the median. Failed trials are excluded from time summaries and preserved in the raw files.",
    ) +
    note(
      "04   /   Limits",
      "The original Linux VM and the GitHub runners are shared machines. CPU affinity kept the engines on designated logical CPUs. Other tasks ran concurrently. Timing varied considerably. There are no electricity readings, cloud invoices, productivity scores or full-day stability measurements.",
    ) +
    note(
      "05   /   Stress tests",
      "Sampled memory tests and Docker limits use different inputs and enforcement. Direct TCP runs use one connection per worker. The HTTP client and PostgreSQL gateway share a separate event loop. See the full <a href='" +
        repo +
        "/blob/main/docs/extended.md'>experiment notes ↗</a> for the procedure and limitations.",
    ) +
    intro(
      "Original toolchains",
      esc(batch.machine.model) +
        " · " +
        batch.machine.arch +
        " · Linux " +
        esc(batch.machine.kernel),
    ) +
    table(
      ["Language", "Version"],
      names.map((n) => [label(n), esc(batch.builds[n].version)]),
    ) +
    `<h2>Raw evidence</h2><div class="downloads">${Object.entries(sources)
      .map(([k, url]) => `<a href="${url}" download="${k}.json">${k}.json</a>`)
      .join("")}</div>`
  );
}
function render() {
  app.innerHTML = `<div class="top"><div class="wrap"><div class="brand"><img src="${import.meta.env.BASE_URL}mark.svg" width="31" alt="">Under Load</div>
    <nav>${["Results", "Findings", "Method"].map((p) => `<button data-page="${p}" aria-pressed="${page === p}">${p}</button>`).join("")}</nav>
    <a class="repo" href="${repo}" aria-label="GitHub source">${svg(siGithub)}<span>Source</span></a></div></div>
    <main class="wrap"><div class="hero"><div><div class="eyebrow">EXPERIMENT 01 <span>/</span> 23 DEC 2026</div>
    <h1>Dispatch engine</h1>
    <p>Seven languages reroute trips through road closures and track failures across millions of events.</p>
    <div class="meta"><span class="light"></span> ${batch.checks.randomRoutes} random routes <span>·</span> ${fmt(batch.checks.telemetryRows)} test events per engine</div></div>
    <canvas aria-label="Computed shortest path from A to B on the first 384 by 384 map" width="1010" height="444"></canvas></div>
    ${page === "Results" ? `<div class="tabs">${groups.map((g, i) => `<button data-group="${i}" aria-pressed="${group === i}">${g}</button>`).join("")}</div><div id="panel"></div>` : `<div id="panel" class="method">${page === "Findings" ? findings() : methods()}</div>`}
    <footer><span>UNDER LOAD &nbsp; / &nbsp; 01</span><a href="${repo}/tree/main/results">Evidence on GitHub</a></footer></main>`;
  draw(document.querySelector("canvas"), batch.cases.city);
  if (page === "Results") renderPanel();
}
app.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.page) {
    page = d.page;
    render();
  } else if (d.group) {
    group = +d.group;
    metric = "wallMs";
    selected = group === 1 ? "flood" : "city";
    document
      .querySelectorAll("[data-group]")
      .forEach((t) => t.setAttribute("aria-pressed", String(t === b)));
    renderPanel();
  } else {
    if (d.case) selected = d.case;
    if (d.metric) metric = d.metric;
    if (d.phase) phase = +d.phase;
    if (d.arch) arch = d.arch;
    if (d.runset) runSet = d.runset;
    if (d.traffic) traffic = d.traffic;
    renderPanel();
  }
  const key = Object.keys(d)[0];
  document
    .querySelector(`[data-${key}="${d[key]}"]`)
    ?.focus({ preventScroll: true });
});
async function init() {
  data = Object.fromEntries(
    await Promise.all(
      Object.entries(sources).map(async ([k, url]) => [
        k,
        await fetch(url).then((r) => {
          if (!r.ok) throw new Error("Missing evidence " + k);
          return r.json();
        }),
      ]),
    ),
  );
  ({ batch, live, tuning } = data);
  render();
}
init().catch((err) => {
  console.error(err);
  app.textContent =
    "The evidence files could not be loaded. Check the bundled data and reload the page.";
});
