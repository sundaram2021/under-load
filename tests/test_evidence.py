"""Run these offline. Never regenerate observations to make a check pass."""

import json
from pathlib import Path
import unittest
from collections import Counter

from bench.fixtures import digest, routes
from bench.live import percentile
from bench.run import COMMANDS, SOURCES

DATA = Path("results")


def load(name):
    return json.loads((DATA / (name + ".json")).read_text())


class Evidence(unittest.TestCase):
    def test_sources_and_small_oracle(self):
        batch = load("batch")
        self.assertEqual(set(batch["builds"]), set(COMMANDS))
        for name, file in zip(COMMANDS, SOURCES):
            self.assertEqual(
                batch["builds"][name]["source"], digest(Path("src") / file)
            )
        # A single node, including edits that close both endpoints.
        for seed in range(1, 8):
            test, expected = routes(1, seed, 80, True)
            actual = [
                b"0" if int(line.split()[-1]) else b"-1"
                for line in test.splitlines()[1:]
            ]
            self.assertEqual(expected.splitlines(), actual + [b"."])

    def test_batches(self):
        for kind in ["batch", "tuning", "large"]:
            doc = load(kind)
            self.assertTrue(doc["complete"])
            keys = Counter()
            languages = ["Java", "JavaScript"] if kind == "tuning" else COMMANDS
            for row in doc["samples"]:
                key = row["case"]
                keys[row["language"], key, row["capMiB"], row["round"]] += 1
                self.assertIn(row["status"], ["ok", "memory"])
                self.assertGreater(row["wallMs"], 0)
                self.assertGreater(row["peakKiB"], 0)
                if row["status"] == "ok":
                    self.assertEqual(row["exit"], 0)
                    self.assertFalse(row["overLimit"])
                    self.assertEqual(row["output"], doc["cases"][key]["output"])
                else:
                    self.assertGreater(row["capMiB"], 0)
                    self.assertTrue(row["overLimit"])
            expected = Counter()
            for name in languages:
                for key in doc["cases"]:
                    rounds = (
                        1
                        if kind == "large"
                        else 10
                        if key in ("city", "events", "startup")
                        else 3
                    )
                    for cap in [0, 64, 128] if key == "flood" else [0]:
                        for rep in range(1, rounds + 1):
                            expected[name, key, cap, rep] += 1
            self.assertEqual(keys, expected)
        self.assertEqual(
            load("batch")["cases"]["flood"], load("tuning")["cases"]["flood"]
        )

    def test_live(self):
        doc = load("live")
        self.assertTrue(doc["complete"])
        self.assertEqual(set(doc["languages"]), set(COMMANDS))
        for row in doc["languages"].values():
            self.assertEqual(
                Counter(s["workers"] for s in row["scale"]), {1: 3, 2: 3, 4: 3}
            )
            self.assertTrue(all(s["jobs"] == doc["jobs"] for s in row["scale"]))
            self.assertGreater(row["restartMs"], 0)
            self.assertGreaterEqual(row["soak"]["elapsedMs"], 20000)
            self.assertGreater(row["soak"]["checked"], 0)
            http = row["http"]
            self.assertEqual(http["committed"], sum(p["ok"] for p in http["phases"]))
            self.assertEqual(
                [p["phase"] for p in http["phases"]],
                ["steady", "burst", "slow database", "disconnect", "recovery"],
            )
            for p in http["phases"]:
                trace = p["trace"]
                good = [t for s, t, _ in trace if s == 200]
                self.assertEqual(len(trace), p["sent"])
                self.assertEqual(len(trace), p["rate"] * doc["seconds"])
                self.assertEqual(len(good), p["ok"])
                self.assertEqual(sum(s == 503 for s, _, _ in trace), p["rejected"])
                self.assertEqual(sum(t <= 100 for t in good), p["onTime"])
                self.assertEqual(percentile(good, 0.99), p["p99"])
                self.assertEqual(percentile(good, 0.50), p["p50"])
                self.assertEqual(
                    percentile([lag for _, _, lag in trace], 0.99), p["lag99"]
                )

    def test_edits(self):
        doc = load("edit")
        self.assertTrue(doc["complete"])
        self.assertEqual(
            Counter((x["language"], x["cutoff"]) for x in doc["changes"]),
            Counter((n, v) for n in COMMANDS for v in range(250, 254)),
        )

    def test_report_matches_evidence(self):
        from bench.tables import render

        report = Path("docs/findings.md").read_text()
        for key, value in render(DATA).items():
            self.assertIn(value, report, key)
