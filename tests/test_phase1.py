import csv
import tempfile
import unittest
from pathlib import Path

from adlab.__main__ import export
from adlab.experiment import UniformRandom, simulate
from adlab.world import ADS, DELAYS, WINDOW, Context, Draw, outcome, probabilities


class FirstOnly(UniformRandom):
    def __init__(self):
        self.requests = 0
        self.observed = []

    def distribution(self, context, ads):
        self.requests += 1
        return [1.0] + [0.0] * (len(ads) - 1)

    def observe(self, feedback):
        self.observed.append((self.requests, feedback))


class TestWorld(unittest.TestCase):
    user = Context("games", "android", 12)

    def test_device_and_interest_matter(self):
        best = probabilities(self.user, ADS[0])
        for ad in ADS[1:]:
            p, q = probabilities(self.user, ad)
            self.assertGreater(best[0] * best[1], p * q)

    def test_delay_distributions(self):
        for pmf in DELAYS.values():
            self.assertEqual(len(pmf), WINDOW + 1)
            self.assertAlmostEqual(sum(pmf), 1)
            self.assertTrue(all(x >= 0 for x in pmf))

    def test_click_gate_and_maturity(self):
        def result(*values):
            return outcome(self.user, ADS[0], Draw(*values))
        self.assertEqual(result(.999, 0, 0), (False, 0, 0))
        self.assertEqual(result(0, .999, 0), (True, 0, WINDOW))
        self.assertEqual(result(0, 0, 0), (True, 1, 0))
        self.assertEqual(result(0, 0, .999), (True, 1, WINDOW))


class TestExperiment(unittest.TestCase):
    def test_reproducibility_and_shared_traffic(self):
        args = dict(days=2, per_day=200, seed=10)
        a = simulate(UniformRandom(), **args)
        b = simulate(FirstOnly(), **args)
        self.assertEqual(a, simulate(UniformRandom(), **args))
        self.assertEqual([x.context for x in a.impressions], [x.context for x in b.impressions])
        self.assertTrue(all(x.propensity == 1 / 6 for x in a.impressions))

    def test_only_selected_ad_and_only_when_due(self):
        policy = FirstOnly()
        days, n = 10, 500
        run = simulate(policy, days=days, per_day=n)
        self.assertEqual(len(policy.observed), n * days)
        self.assertEqual([f for _, f in policy.observed], run.feedback)
        self.assertEqual(sorted(f.impression.request_id for f in run.feedback),
                         list(range(1, days * n + 1)))
        self.assertTrue(any(f.installed and f.observed_day > f.impression.day
                            for f in run.feedback))
        for count, event in policy.observed:
            i = event.impression
            self.assertEqual((i.ad, i.propensity), ("A", 1))
            self.assertEqual(count, min(days, event.observed_day) * n)
            lag = event.observed_day - i.day
            self.assertTrue(0 <= lag <= WINDOW)
            if not i.clicked:
                self.assertEqual((lag, event.installed), (0, 0))
            elif not event.installed:
                self.assertEqual(lag, WINDOW)

    def test_drain_and_accounting(self):
        run = simulate(UniformRandom(), days=1, per_day=1000)
        self.assertEqual(len(run.daily), 1 + WINDOW)
        self.assertGreater(run.daily[0].pending, 0)
        self.assertEqual(run.daily[-1].pending, 0)
        pending = 0
        for day in run.daily:
            if day.day > 1:
                self.assertEqual(day.impressions, 0)
            pending += day.impressions - day.installs_received - day.negatives_received
            self.assertEqual(day.pending, pending)
            self.assertGreaterEqual(pending, 0)

    def test_no_future_information_in_impression_log(self):
        with tempfile.TemporaryDirectory() as dirname:
            path = Path(dirname)
            export(simulate(UniformRandom(), days=1, per_day=3), path)
            with (path / "impressions.csv").open(encoding="utf-8-sig") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 3)
            self.assertEqual(set(rows[0]), {"request_id", "day", "interest",
                "device", "hour", "ad", "propensity", "clicked"})

    def test_invalid_length(self):
        with self.assertRaises(ValueError):
            simulate(UniformRandom(), days=0)
