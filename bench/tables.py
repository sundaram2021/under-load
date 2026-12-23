"""Render experiment tables from the public evidence. No sorting by score."""

from pathlib import Path
from statistics import median
import json
from .run import COMMANDS


def table(head, values):
    out = [
        "| " + " | ".join(["Language", *head]) + " |",
        "| --- |" + " ---: |" * len(head),
    ]
    for n in COMMANDS:
        out.append("| " + " | ".join([n, *values(n)]) + " |")
    return "\n".join(out)


def render(folder):
    def read(name):
        d = json.loads((folder / (name + ".json")).read_text())
        if not d["complete"]:
            raise ValueError(f"Incomplete {name}")
        return d

    batch, big, tuning, live, edit = map(
        read, ["batch", "large", "tuning", "live", "edit"]
    )

    def samples(n, k, doc=batch, cap=0):
        return [
            s
            for s in doc["samples"]
            if s["language"] == n
            and s["case"] == k
            and s["capMiB"] == cap
            and s["status"] == "ok"
        ]

    def mid(n, k, field="wallMs", doc=batch, scale=1):
        vals = [r[field] / scale for r in samples(n, k, doc)]
        return f"{median(vals):,.2f}" if vals else "—"

    def range_ms(n, k):
        vals = [r["wallMs"] for r in samples(n, k)]
        return f"{min(vals):,.0f}–{max(vals):,.0f}"

    def capacity(n, doc):
        if not any(r["language"] == n for r in doc["samples"]):
            return ["—", "—", "—"]
        return [mid(n, "flood", "peakKiB", doc, 1024)] + [
            str(len(samples(n, "flood", doc, c))) + "/3" for c in (64, 128)
        ]

    def worker(n):
        item = live["languages"][n]
        return [
            f"{median(s['wallMs'] for s in item['scale'] if s['workers'] == w):,.1f}"
            for w in (1, 2, 4)
        ] + [f"{item['restartMs']:,.1f}", f"{item['soak']['checked']:,}"]

    def builds(n):
        item = batch["builds"][n]
        changes = [
            r for r in edit["changes"] if r["language"] == n and r["cutoff"] > 250
        ]
        return [
            mid(n, "startup"),
            f"{item['bytes'] / 1024:,.2f}",
            f"{item['buildMs'][0]:,.1f}" if item["buildMs"] else "—",
            f"{median(c['buildMs'] for c in changes):,.1f}" if item["buildMs"] else "—",
            f"{median(c['buildAndTestMs'] for c in changes):,.1f}",
        ]

    return {
        "routes": table(
            [
                "City, ms",
                "City range",
                "Region, ms",
                "Region range",
                "Region CPU, ms",
                "Region MiB",
            ],
            lambda n: [
                mid(n, "city"),
                range_ms(n, "city"),
                mid(n, "region"),
                range_ms(n, "region"),
                mid(n, "region", "cpuMs"),
                mid(n, "region", "peakKiB", scale=1024),
            ],
        ),
        "logs": table(
            [
                "200k, ms",
                "1M skewed, ms",
                "2.5M, ms",
                "40M, s",
                "40M CPU, s",
                "40M MiB",
            ],
            lambda n: [mid(n, k) for k in ("events", "hotspot", "flood")]
            + [
                mid(n, "gigalog", f, big, scale)
                for f, scale in (("wallMs", 1000), ("cpuMs", 1000), ("peakKiB", 1024))
            ],
        ),
        "memory": table(
            ["MiB", "64", "128", "Follow-up MiB", "64", "128"],
            lambda n: capacity(n, batch) + capacity(n, tuning),
        ),
        "live": table(
            [
                "1 worker, ms",
                "2 workers, ms",
                "4 workers, ms",
                "Restart, ms",
                "Verified in 20 s",
            ],
            worker,
        ),
        "api": table(
            ["Steady", "Burst", "Delay", "Drop", "Recovery", "Commits"],
            lambda n: [
                f"{p['ok']}/{p['sent']}" for p in live["languages"][n]["http"]["phases"]
            ]
            + [str(live["languages"][n]["http"]["committed"])],
        ),
        "build": table(
            [
                "Launch, ms",
                "KiB",
                "First build, ms",
                "Edit build, ms",
                "Edit + check, ms",
            ],
            builds,
        ),
    }


if __name__ == "__main__":
    for title, result in render(Path("results")).items():
        print("##", title, "\n")
        print(result + "\n")
