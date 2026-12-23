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

const files = import.meta.glob("../../results/*.json", {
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
  page = "Results";
const rows = (
  key,
  name,
  cap = 0,
  source = key === "gigalog" ? data.large : batch,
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
    routing ? ["city", "region"] : ["events", "hotspot", "flood", "gigalog"]
  ).filter((k) => k !== "gigalog" || data.large);
  const test = (selected === "gigalog" ? data.large : batch).cases[selected];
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
    <span class="tag">${selected === "gigalog" ? "Single pass" : "Fresh processes"}</span></header>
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
  const n = names.find(get);
  if (!n || !get(n).http) return "No HTTP series recorded.";
  const phases = get(n).http.phases;
  return (
    intro(
      "HTTP and PostgreSQL",
      `Shared loopback gateway · Two workers · ${phases[phase].rate} scheduled requests/s for ${live.seconds} seconds`,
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
          fmt(s.p99),
          fmt(s.lag99),
        ];
      }),
    ) +
    note(
      "Shared hardware affected the client",
      "Times start when the request was scheduled. Client lag is the delay before it was sent. Some requests started late, so these results describe this entire setup. They cannot establish a language’s server capacity.",
    ) +
    note(
      "What failed",
      "The burst raises offered traffic tenfold. The next phase adds 50 ms to a database transaction. We then close both database connections. Each worker reconnects after a failed request. Recovery repeats the usual traffic rate.",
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
function renderPanel() {
  document.querySelector("#panel").innerHTML = [
    batchPanel,
    batchPanel,
    memoryPanel,
    workerPanel,
    servicePanel,
    buildPanel,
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
      "These findings belong to the recorded programs and host. All tables follow alphabetical order.",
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
      "The stability window was short",
      "The workers verified " +
        fmt(hot) +
        " more routes across seven 20-second runs. This checks repeated use in one process. A 24-hour trial and an isolated hardware rerun remain open.",
    )
  );
}

function methods() {
  return (
    intro(
      "How the study works",
      "One project, seven implementations and two independent checks.",
    ) +
    note(
      "01   /   Routes",
      "Every cell charges one to nine units to enter, or blocks access. All workers use ten rotating distance buckets. A separate Python solver uses a binary heap and verifies every route.",
    ) +
    note(
      "02   /   Events",
      "Only /dispatch/ paths count. An event fails at 250 ms or above, or at status 500 or above. The verifier tracks the previous successful event to check each failure streak.",
    ) +
    note(
      "03   /   Measurements",
      "The Linux runner rotates the order of fresh processes. Times include file input and output. Dots show individual observations. The middle observation, or the mean of the middle two, is the median. Failed trials are excluded from time summaries and preserved in the raw files.",
    ) +
    note(
      "04   /   Limits",
      "These observations came from a shared virtual machine. CPU affinity kept the engines on designated logical CPUs. Other tasks ran concurrently. Timing varied considerably. There are no electricity readings, cloud invoices, productivity scores or full-day stability measurements.",
    ) +
    intro(
      "Toolchains",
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
        await (await fetch(url)).json(),
      ]),
    ),
  );
  ({ batch, live, tuning } = data);
  render();
}
init().catch((err) => {
  console.error(err);
  app.textContent =
    "The evidence files could not be loaded. Run the viewer from the repository using Vite.";
});
