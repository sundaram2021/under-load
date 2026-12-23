"""Offline checks for the second round. No compilers or network needed."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import unittest

from bench.endurance import make_jobs
from bench.fixtures import shortest
from bench.live import percentile
from bench.pressure import tenants, barrier, LIMITS
from bench.run import COMMANDS
from bench.sync_viewer import sync


def data(key):
    return json.loads((Path("results") / f"{key}.json").read_text())


class Extended(unittest.TestCase):
    def test_standalone_copy(self):
        sync(check=True)
        self.assertNotIn("../results", Path("viewer/src/main.js").read_text())
        self.assertNotIn("../results", Path("viewer/vite.config.js").read_text())

    def test_pressure_references(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case"
            for func, params in ((tenants, [16]), (barrier, [7, 17])):
                meta = func(path, *params)
                actual = sp.check_output(
                    [sys.executable, "-I", "src/dispatch.py"],
                    input=path.read_bytes(),
                    timeout=10,
                )
                self.assertEqual(sha256(actual).hexdigest(), meta["output"])
            # Verify detour formula against a heap on a small, changing map.
            grid = bytearray(49)
            result = []
            for command in path.read_text().splitlines()[1:]:
                start, end, cell, cost = map(int, command.split())
                grid[cell] = cost
                result.append(str(shortest(grid, 7, start, end)))
            self.assertEqual(actual.decode().splitlines(), result + ["."])

    def test_extreme_cases(self):
        sources = {n: r["source"] for n, r in data("batch")["builds"].items()}
        for case in ("pressure", "continent"):
            doc = data(case)
            self.assertTrue(doc["complete"])
            if case == "pressure":
                self.assertEqual(doc["sources"], sources)
                self.assertEqual(doc["limits"], LIMITS)
            keys = Counter()
            for row in doc["samples"]:
                k = row["case"]
                v = row.get("variant", "base")
                cap = row["capMiB"]
                keys[row["language"], k, v, cap, row["round"]] += 1
                if row["status"] == "memory":
                    self.assertGreater(cap, 0)
                    self.assertTrue(row["overLimit"])
                    self.assertEqual(k, "tenants")
                else:
                    self.assertEqual(row["status"], "ok")
                    self.assertFalse(row["overLimit"])
                    self.assertEqual(row["exit"], 0)
                    self.assertEqual(row["output"], doc["cases"][k]["output"])
            expected = Counter()
            for lang in COMMANDS:
                if case == "continent":
                    expected[lang, case, "base", 0, 1] += 1
                    continue
                for rep in range(1, 4):
                    expected[lang, "barrier", "base", 0, rep] += 1
                for cap in LIMITS:
                    expected[lang, "tenants", "base", cap, 1] += 1
                    if lang in ("Java", "JavaScript"):
                        expected[lang, "tenants", "tuned", cap, 1] += 1
            self.assertEqual(keys, expected)

    def test_architectures(self):
        baseline = data("batch")
        for key in ["native", "replica", "quotas"]:
            runners = data(key)["runners"]
            self.assertEqual(set(runners), {"x86_64", "aarch64"})
            for arch, r in runners.items():
                self.assertEqual(r["machine"]["arch"], arch)
                self.assertEqual(set(r["languages"]), set(COMMANDS))
                if key in ("native", "replica"):
                    for case in ("city", "flood"):
                        self.assertEqual(r["cases"][case], baseline["cases"][case])
                else:
                    self.assertEqual(r["case"], baseline["cases"]["flood"])
                    self.assertEqual(set(r["variants"]), {"JavaScript", "Java"})
                for group in ["languages", "variants"]:
                    for name, row in r.get(group, {}).items():
                        if key in ("native", "replica"):
                            self.assertEqual(
                                row["build"]["source"],
                                baseline["builds"][name]["source"],
                            )
                            self.assertEqual(
                                Counter(
                                    (s["case"], s["trial"]) for s in row["samples"]
                                ),
                                Counter(
                                    (k, i)
                                    for k in ["city", "flood"]
                                    for i in range(1, 4)
                                ),
                            )
                            for s in row["samples"]:
                                self.assertEqual(s["status"], "ok")
                                self.assertEqual(
                                    s["output"], r["cases"][s["case"]]["output"]
                                )
                            row = row["container"]
                            expected = [(m, 1, 1) for m in (64, 128, 256, 512)]
                        else:
                            expected = [(64, 1, i) for i in range(1, 4)]
                            if group == "languages":
                                expected += [
                                    (512, c, i)
                                    for i in range(1, 4)
                                    for c in [0.5, 1, 2]
                                ] + [(32, 1, 1)]
                        self.assertIn("@sha256:", row["base"])
                        self.assertGreater(row["imageBytes"], 0)
                        self.assertEqual(
                            Counter(
                                (s["mib"], s.get("cpus", 1), s.get("trial", 1))
                                for s in row["limits"]
                            ),
                            Counter(expected),
                        )
                        for s in row["limits"]:
                            if s["ok"]:
                                self.assertFalse(s["oom"])
                                self.assertEqual(s["exit"], 0)
                                self.assertEqual(
                                    s["output"], baseline["cases"]["flood"]["output"]
                                )
                            else:
                                self.assertNotEqual(s["exit"], 0)
                                self.assertLess(s["mib"], 512)

    def test_process_pools_and_direct_tcp(self):
        for key in ["scale8", "transport"]:
            d = data(key)
            self.assertTrue(d["complete"])
            self.assertEqual(set(d["languages"]), set(COMMANDS))
            for r in d["languages"].values():
                direct = key == "transport"
                samples = r["samples" if direct else "scale"]
                widths = [1, 8, 16] if direct else [1, 2, 4, 8]
                self.assertEqual(
                    Counter((s["workers"], s["round"]) for s in samples),
                    Counter(
                        (w, i + 1) for w in widths for i in range(3 if direct else 5)
                    ),
                )
                for s in samples:
                    self.assertEqual(s["jobs"], d["jobs"])
                    self.assertGreater(s["wallMs"], 0)
                    if direct:
                        self.assertEqual(len(s["latencyMs"]), d["jobs"])
                        for p in [50, 99]:
                            self.assertEqual(
                                s[f"p{p}"], percentile(s["latencyMs"], p / 100)
                            )
                if direct:
                    self.assertTrue(r["retryVerified"])
                    self.assertGreater(r["sentBeforeKill"], 0)
                    self.assertGreater(r["retryMs"], 0)

    def test_transactions(self):
        for key in ["saturation", "hosted"]:
            with self.subTest(host=key):
                self.verify_transactions(data(key))

    def verify_transactions(self, doc):
        self.assertTrue(doc["complete"])
        self.assertEqual(set(doc["languages"]), set(COMMANDS))
        for row in doc["languages"].values():
            db = row["http"]
            self.assertEqual([s["rate"] for s in db["phases"]], [40, 1000, 40, 40, 40])
            trace = [t for p in db["phases"] for t in p["trace"]]
            self.assertEqual(len(trace), 2320)
            self.assertEqual(
                db["transportFailures"], [i for i, t in enumerate(trace) if t[0] == 0]
            )
            self.assertLessEqual(
                set(db["unacknowledged"]), set(db["transportFailures"])
            )
            self.assertEqual(
                db["committed"],
                len(db["unacknowledged"]) + sum(p["ok"] for p in db["phases"]),
            )
            for p in db["phases"]:
                times = [t for code, t, _ in p["trace"] if code == 200]
                self.assertEqual(p["sent"], len(p["trace"]))
                self.assertEqual(p["rejected"], sum(t[0] == 503 for t in p["trace"]))
                self.assertEqual(p["ok"], len(times))
                self.assertEqual(p["onTime"], sum(t <= 100 for t in times))
                self.assertEqual(p["p99"], percentile(times, 0.99))
                self.assertEqual(
                    p["lag99"], percentile([t[2] for t in p["trace"]], 0.99)
                )

    def test_report(self):
        from bench.extended import render

        report = Path("docs/extended.md").read_text()
        for key, t in render().items():
            self.assertIn(t, report, key)

    def test_checkpoint(self):
        r = data("endurance")
        jobs = make_jobs()
        for key, col in [("input", 0), ("output", 1)]:
            self.assertEqual(r[key], sha256(b"".join(j[col] for j in jobs)).hexdigest())
        self.assertNotIn("failure", r)
        self.assertEqual(r["sources"], data("pressure")["sources"])
        prev = 0
        seconds = 0
        for p in r["checkpoints"]:
            self.assertGreater(p["roundsPerWorker"], prev)
            self.assertGreater(p["seconds"], seconds)
            self.assertEqual(set(p["rssKiB"]), set(COMMANDS))
            prev, seconds = p["roundsPerWorker"], p["seconds"]
        self.assertGreaterEqual(seconds, 600)
        self.assertEqual(r["complete"], seconds >= r["targetSeconds"])
