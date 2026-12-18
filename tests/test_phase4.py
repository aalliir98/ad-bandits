import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from adlab.experiment import UniformRandom, simulate
from adlab.ope.benchmark import main, summarize
from adlab.ope.estimators import diagnostics, score
from adlab.ope.real import criteo, load_obd, obd, parse_criteo, prepare
from adlab.ope.simulation import experiment, join_feedback


class EstimatorTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(action=[0, 1], reward=[1, 0], propensity=[.5, .5],
                         logging=[[.5, .5]] * 2, target=[[1., 0.], [.75, .25]],
                         predictions=[[.7, .1], [.2, .4]])

    def test_hand_calculation(self):
        result = score(**self.data)
        np.testing.assert_allclose(result.weight, [2, .5])
        np.testing.assert_allclose(result.dr, [1.3, .05])
        estimates = result.estimates()
        self.assertEqual(estimates["IPS"], 1.)
        self.assertEqual(estimates["SNIPS"], .8)
        self.assertAlmostEqual(estimates["DM"], .475)
        self.assertAlmostEqual(estimates["DR"], .675)
        self.assertAlmostEqual(diagnostics(result.weight)["ess"], 6.25 / 4.25)

    def test_on_policy(self):
        self.data["target"] = self.data["logging"]
        result = score(**self.data)
        for method in ("IPS", "SNIPS"):
            self.assertEqual(result.estimates()[method], .5)
        self.assertEqual(diagnostics(result.weight)["ess"], 2)

    def test_no_matches(self):
        self.data["target"] = [[0, 1], [1, 0]]
        result = score(**self.data)
        self.assertIsNone(result.estimates()["SNIPS"])
        self.assertEqual(diagnostics(result.weight)["ess"], 0)
        self.assertEqual(result.estimates()["DR"], result.estimates()["DM"])

    def test_reject_unsupported_action_even_when_unobserved(self):
        self.data.update(logging=[[1, 0], [0, 1]], propensity=[1, 1])
        with self.assertRaisesRegex(ValueError, "support"):
            score(**self.data)

    def test_bad_inputs(self):
        for key, value in [("propensity", [None, .5]), ("propensity", [0, .5]),
                           ("propensity", [.1, .5]), ("target", [[.3, .9]]*2),
                           ("target", [[-.1, 1.1]]*2), ("action", [-1, 0]),
                           ("reward", [0, .5]), ("predictions", [[0, np.nan]]*2),
                           ("logging", [[1]]*2), ("action", [0])]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                score(**{**self.data, key: value})

    def test_block_bootstrap_keeps_full_days(self):
        data = {k: v*2 for k, v in self.data.items()}
        ci = score(**data).block_intervals([1, 1, 2, 2], np.random.default_rng(42))
        np.testing.assert_allclose(ci["SNIPS"], [.8, .8])


class SimulationTests(unittest.TestCase):
    def test_delayed_join_and_missing_feedback(self):
        run = simulate(UniformRandom(), days=3, per_day=100)
        run.feedback.reverse()
        self.assertEqual([f.impression for f in join_feedback(run)], run.impressions)
        run.feedback.pop()
        with self.assertRaises(ValueError):
            join_feedback(run)

    def test_paired_world_and_deterministic_streams(self):
        task = (0, 1, 2, 30)
        rows, sample = experiment(task)
        self.assertEqual((rows, sample), experiment(task))
        self.assertEqual(len(rows), 6)
        for first, second in zip(rows[:3], rows[3:]):
            for key in ("policy", "expected_ipm", "realized_ipm", "DM"):
                self.assertEqual(first[key], second[key])
        self.assertAlmostEqual(rows[2]["IPS"], rows[2]["realized_ipm"])
        self.assertEqual(len(sample), 60)
        rows[0]["SNIPS"] = None
        missing = summarize(rows)[1]
        self.assertEqual(missing["missing"], 1)
        self.assertIsNone(missing["estimate"])

    def test_offline_cli_without_public_files(self):
        with tempfile.TemporaryDirectory() as out:
            args = ["bench", "--out", out, "--train-days", "1", "--days", "1",
                    "--per-day", "1", "--seeds", "2"]
            with patch("sys.argv", args):
                main()
            html = (Path(out) / "compare-fa.html").read_text(encoding="utf-8")
            self.assertNotIn("__DATA__", html)
            self.assertIn('"clicks": []', html)
            with (Path(out) / "summary.csv").open(encoding="utf-8") as file:
                self.assertEqual(len(list(csv.DictReader(file))), 24)


class PublicSampleTests(unittest.TestCase):
    def test_ordered_slate_and_selection_correction(self):
        lines = ["example 1: h 1 0.25 2 3", "1 exid:1", "0 exid:1", "0 exid:1",
                 "example 2: h 0 0.5 1 2", "0 exid:2", "0 exid:2"]
        ips, snips = criteo(lines)
        self.assertEqual(ips["expanded_n"], 11)
        self.assertAlmostEqual(ips["ctr_pct"], 100*(2/3)/11)
        self.assertAlmostEqual(snips["ctr_pct"], 100*(2/3)/(10+2/3))
        with self.assertRaises(ValueError):
            list(parse_criteo(lines[:-1]))

    def test_obd_time_split_and_random_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            header = "timestamp,position,item_id,click,propensity_score\n"
            early = "".join(f"2019-11-24,{p},0,0,.1\n" for p in (1, 2, 3))
            late = "2019-11-27,1,1,1,.0125\n2019-11-28,2,2,0,.0125\n"
            for name in ("bts.csv", "random.csv"):
                (folder / name).write_text(header + early + late, encoding="utf-8")
            self.assertEqual(len(list(load_obd(folder / "bts.csv", True))), 3)
            rows = list(obd(folder))
            self.assertEqual(rows[0]["ctr_pct"], 50)
            self.assertEqual(rows[2]["ctr_pct"], 0)
            self.assertEqual(rows[0]["n"], 2)
            with self.assertRaisesRegex(ValueError, "modified"):
                prepare(folder, False)
