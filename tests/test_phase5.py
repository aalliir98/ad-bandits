import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from adlab.ab import benchmark, check
from adlab.ab.statistics import sample_size, summarize, swap_pvalue
from adlab.ab.trial import FACTORIES, SplitTrial, experiment, trial
from adlab.experiment import UniformRandom, simulate
from adlab.world import WINDOW


class Recorder(UniformRandom):
    def __init__(self):
        self.days = []

    def observe_day(self, day, impressions, feedback):
        self.days.append((day, impressions, feedback))


class TestSplitTrial(unittest.TestCase):
    def test_isolated_learners_and_delayed_delivery(self):
        a, b = Recorder(), Recorder()
        split = SplitTrial(a, b, 5, 400, 7)
        run = simulate(split, days=5, per_day=400, seed=7)
        seen = set()
        for policy in (a, b):
            self.assertEqual(len(policy.days), 5 + WINDOW)
            ids, labels = set(), []
            for day, views, events in policy.days:
                self.assertEqual(len(views), 200 if day <= 5 else 0)
                self.assertTrue(all(i.day == day for i in views))
                ids.update(i.request_id for i in views)
                for f in events:
                    self.assertIn(f.impression.request_id, ids)
                    self.assertEqual(f.observed_day, day)
                    labels.append(f.impression.request_id)
            self.assertEqual(sorted(labels), sorted(ids))
            self.assertTrue(seen.isdisjoint(ids))
            seen.update(ids)
        self.assertEqual(seen, set(range(1, 2001)))
        self.assertTrue(any(f.observed_day > 5 for f in run.feedback))

    def test_relabeling_arms_preserves_every_outcome(self):
        # Swap both labels and choice streams. With identical learners the
        # complete event history must be unchanged and the two curves reversed.
        for name in ("ContextualTS", "LinUCB-joint"):
            def build():
                return SplitTrial(FACTORIES[name](), FACTORIES[name](), 4, 100, 8)
            normal, mirror = build(), build()
            mirror.assignment = 1 - mirror.assignment
            mirror.rngs = mirror.rngs[::-1]
            settings = dict(days=4, per_day=100, seed=8)
            self.assertEqual(simulate(normal, **settings), simulate(mirror, **settings))
            for j, r in enumerate(normal.curve):
                self.assertEqual(r, {**mirror.curve[j ^ 1], "arm": r["arm"]})

    def test_independent_rng_and_control_trajectory(self):
        ab, aa = experiment((9, 5, 200, "ContextualTS", "LinUCB-joint"))
        self.assertEqual([r["ipm"] for r in ab[1] if r["arm"] == "A"],
                         [r["ipm"] for r in aa[1] if r["arm"] == "A"])
        self.assertNotEqual(ab[0][1]["policy"], aa[0][1]["policy"])
        self.assertEqual(aa[0][0]["policy"], aa[0][1]["policy"])
        self.assertNotIn("Oracle", FACTORIES)

    def test_completion_and_reproducibility(self):
        args = (2, 4, 100, "ContextualTS", "ContextualTS-joint")
        rows, curve = trial(*args)
        self.assertEqual((rows, curve), trial(*args))
        for r in rows:
            self.assertEqual(r["n"], 200)
            self.assertEqual(r["pending"], 0)
            self.assertEqual(r["installs"], r["installs_at_stop"] + r["late_installs"])
            self.assertLessEqual(r["late_installs"], r["pending_at_stop"])
            self.assertLessEqual(r["installs"], r["clicks"])
            self.assertAlmostEqual(r["ipm"], 1000*r["installs"]/r["n"])
            self.assertAlmostEqual(r["ctr_pct"], 100*r["clicks"]/r["n"])
            after = [x for x in curve if x["arm"] == r["arm"] and x["day"] >= 4]
            self.assertTrue(all(x["n"] == 200 for x in after))
            self.assertTrue(all(first["pending"] >= second["pending"]
                                for first, second in zip(after, after[1:])))

    def test_bad_allocations(self):
        learner = Recorder()
        with self.assertRaises(ValueError):
            SplitTrial(learner, learner, 1, 10, 0)
        for size in (-2, 0, 3):
            with self.assertRaises(ValueError):
                SplitTrial(learner, Recorder(), 1, size, 0)


class TestABStatistics(unittest.TestCase):
    def test_planning(self):
        self.assertEqual(sample_size(.025, .05), 250846)
        self.assertGreater(sample_size(.1, .05), sample_size(.1, .10))
        self.assertGreater(sample_size(.1, .05, power=.9), sample_size(.1, .05))
        for args in [(0, .1), (.5, 0), (.9, .3), (.2, .5, 0), (.2, .1, .05, 1)]:
            with self.assertRaises(ValueError):
                sample_size(*args)

    def test_symmetric_two_sided_swaps(self):
        rng = np.random.default_rng(42)
        self.assertEqual(swap_pvalue([0, 0, 0], rng), 1)
        self.assertEqual(swap_pvalue([1, 1, 1], rng), 2/8)
        self.assertEqual(swap_pvalue([-1, -1, -1], rng), 2/8)
        self.assertEqual(swap_pvalue([1, -1], rng), 1)
        self.assertEqual(swap_pvalue([0]*20, rng), 1)
        with self.assertRaises(ValueError):
            swap_pvalue([1], rng)

    def test_pairing_not_row_order_and_undefined_lift(self):
        rows = [dict(test="AB", arm=k, seed=s, n=1000, ipm=int(k == "B"),
                     ctr_pct=2., stop_ipm=0.) for k in "BA" for s in (2, 0, 1)]
        final, ctr, stop = summarize(rows)
        self.assertEqual(final["delta"], 1.)
        self.assertEqual(final["low"], final["high"])
        self.assertIsNone(final["lift_pct"])
        self.assertIsNone(ctr["p_value"])
        self.assertIsNone(stop["p_value"])
        with self.assertRaises(ValueError):
            summarize(rows[1:])
        with self.assertRaises(ValueError):
            summarize(rows + [rows[0]])

    def test_tiny_end_to_end_and_independent_check(self):
        with tempfile.TemporaryDirectory() as out:
            args = ["bench", "--out", out, "--seeds", "2", "--days", "1",
                    "--per-day", "2", "--control", "Random", "--variant", "LinUCB"]
            with patch("sys.argv", args):
                benchmark.main()
            with patch("sys.argv", ["check", out, "--batches", "2"]):
                check.main()
            folder = Path(out)
            config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["swaps"], 4)
            html = (folder / "compare-fa.html").read_text(encoding="utf-8")
            self.assertNotIn("__DATA__", html)
            self.assertNotIn("NaN", html)
            with (folder / "aa_check.csv").open(encoding="utf-8") as file:
                total, first, second = csv.DictReader(file)
            self.assertEqual(total["trials"], "4")
            self.assertEqual(first["first_seed"], "2")
            self.assertEqual(second["last_seed"], "5")
