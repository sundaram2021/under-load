"""Render every table in the second findings report from the published data."""

from pathlib import Path
from statistics import median
import json
from .tables import table


def render(folder=Path("results")):
    def load(key):
        return json.loads((folder / f"{key}.json").read_text())

    big = load("continent")
    pressure = load("pressure")
    scale = load("scale8")
    transport = load("transport")
    endurance = load("endurance")
    native = load("native")["runners"]
    quotas = load("quotas")["runners"]
    tables = {}

    def pressure_row(name):
        items = [
            r
            for r in pressure["samples"]
            if r["language"] == name and r["variant"] == "base"
        ]
        caps = {r["capMiB"]: r for r in items if r["case"] == "tenants"}
        return [f"{caps[0]['peakKiB'] / 1024:.2f}"] + [
            "OK" if caps[c]["status"] == "ok" else "Limit"
            for c in pressure["limits"][1:]
        ]

    def routing(name):
        s = next(x for x in big["samples"] if x["language"] == name)
        barriers = [
            r["wallMs"]
            for r in pressure["samples"]
            if r["language"] == name and r["case"] == "barrier" and r["status"] == "ok"
        ]
        return [
            f"{s['wallMs']:,.1f}",
            f"{s['cpuMs']:,.1f}",
            f"{s['peakKiB'] / 1024:.2f}",
            f"{median(barriers):,.1f}",
        ]

    tables["routing"] = table(
        ["Grid ms", "Grid CPU ms", "Grid MiB", "Gate ms"], routing
    )
    tables["tenants"] = table(
        ["Peak MiB", *[str(m) for m in pressure["limits"][1:]]], pressure_row
    )

    def arch_row(name):
        cells = []
        for r in native.values():
            s = r["languages"][name]
            cells.extend(
                f"{median(i['wallMs'] for i in s['samples'] if i['case'] == k):,.1f}"
                for k in ("city", "flood")
            )
        return cells

    def docker_row(name):
        cells = []
        for k, r in native.items():
            s = r["languages"][name]["container"]
            mini = next(
                x for x in quotas[k]["languages"][name]["limits"] if x["mib"] == 32
            )

            def status(x):
                return "OK" if x["ok"] else "OOM" if x["oom"] else f"Exit {x['exit']}"

            cells.extend(
                [
                    f"{s['imageBytes'] / 1048576:.2f}",
                    status(mini),
                    status(s["limits"][0]),
                ]
            )
        return cells

    tables["native"] = table(
        ["x64 city", "x64 logs", "ARM64 city", "ARM64 logs"], arch_row
    )
    tables["docker"] = table(
        ["x64 MiB", "x64 32", "x64 64", "ARM64 MiB", "ARM64 32", "ARM64 64"], docker_row
    )

    def cpu_row(name):
        cells = []
        for r in quotas.values():
            trials = r["languages"][name]["limits"]
            for cpu in [0.5, 1, 2]:
                t = median(
                    i["wallMs"]
                    for i in trials
                    if i["cpus"] == cpu and i["mib"] == 512 and i["ok"]
                )
                cells.append(f"{t:,.0f}")
        return cells

    tables["cpu"] = table(
        ["x64 ½", "x64 1", "x64 2", "ARM64 ½", "ARM64 1", "ARM64 2"], cpu_row
    )

    def parallel(name):
        def times(trials, widths):
            return [
                f"{median(i['wallMs'] for i in trials if i['workers'] == w):,.1f}"
                for w in widths
            ]

        tcp = transport["languages"][name]
        return (
            times(scale["languages"][name]["scale"], [1, 2, 4, 8])
            + times(tcp["samples"], [1, 8, 16])
            + [f"{tcp['retryMs']:,.1f}"]
        )

    tables["parallel"] = table(
        ["Pipe 1", "Pipe 2", "Pipe 4", "Pipe 8", "TCP 1", "TCP 8", "TCP 16", "Retry"],
        parallel,
    )

    def stability(name):
        memory = [p["rssKiB"][name] / 1024 for p in endurance["checkpoints"]]
        return [f"{x:,.2f}" for x in (memory[0], max(memory), memory[-1])]

    tables["endurance"] = table(
        ["First MiB", "Maximum observed MiB", "Last MiB"], stability
    )
    for k in ("saturation", "hosted"):
        series = load(k)

        def burst(name):
            d = series["languages"][name]["http"]
            b = d["phases"][1]
            return [
                str(b["ok"]),
                str(b["onTime"]),
                str(b["rejected"]),
                str(b["sent"] - b["ok"] - b["rejected"]),
                f"{b['lag99']:,.1f}",
                str(d["phases"][-1]["ok"]),
                str(d["committed"]),
            ]

        tables[k] = table(
            [
                "Correct",
                "≤100 ms",
                "503",
                "No reply",
                "Lag p99 ms",
                "Recovery /80",
                "All commits",
            ],
            burst,
        )
    return tables


if __name__ == "__main__":
    for name, body in render().items():
        print(name, body, sep="\n")
