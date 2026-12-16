"""Phase 3: check the information boundary, models and two evaluations."""
import unittest
from unittest.mock import patch

import numpy as np

from adlab.delay.benchmark import summarize
from adlab.delay.data import CATEGORY, GROUPS, History, Snapshot, group
from adlab.delay.evaluation import forecast, prediction_metrics, walkthrough
from adlab.delay.models import (METHODS, fit, kaplan_meier, logistic,
                                loss_gradient, remaining)
from adlab.delay.policies import DelayedLinUCB, DelayedTS
from adlab.experiment import Feedback, Impression, UniformRandom, simulate
from adlab.features import DIM, features
from adlab.policies.classic import INDEX
from adlab.world import Context, WINDOW

USER = Context("games", "android", 11)


def click(i, day=1, clicked=True):
    return Impression(i, day, USER, "A", 1., clicked)


def snapshot(age, delay):
    return Snapshot(np.zeros(len(age), dtype=int), np.array(age), np.array(delay),
                    np.ones((len(age), DIM)))


class TestEstimators(unittest.TestCase):
    def test_features_use_only_input_and_ad(self):
        self.assertEqual(group(USER, "A"), 3)
        self.assertEqual(group(USER, "D"), 4)
        self.assertEqual(group(USER, "F"), 8)
        self.assertEqual(group(Context("games", "android", 23), "A"), 3)

    def test_gradient_and_minimum(self):
        n = np.arange(1, GROUPS+1) * 10.
        y = n/4
        theta = np.array([-1., .3, -.4])
        loss, grad = loss_gradient(theta, n, y)
        h = 1e-5
        for direction, expected in zip(np.eye(3), grad):
            diff = (loss_gradient(theta+h*direction, n, y)[0]
                    - loss_gradient(theta-h*direction, n, y)[0]) / (2*h)
            self.assertAlmostEqual(expected, diff, places=6)
        value, gradient = loss_gradient(logistic(n, y), n, y)
        self.assertLess(value, loss)
        np.testing.assert_allclose(gradient, 0., atol=1e-5)

    def test_empty_clicks_have_finite_defaults(self):
        data = History().snapshot()
        for method in METHODS:
            result = fit(data, method)
            self.assertEqual(len(result.credit), 0)
            np.testing.assert_allclose(result.probability, .1)
        with self.assertRaises(ValueError):
            fit(data, "other")

    def test_mature_ignores_even_early_positives(self):
        data = snapshot([1, 0], [1, -1])
        np.testing.assert_allclose(fit(data, "mature").probability, .1)
        self.assertGreater(fit(data, "naive").probability[0], .1)

    def test_weighting_uses_only_mature_delay_histogram(self):
        data = snapshot([7, 7, 0, 0], [2, -1, 0, -1])
        result = fit(data, "weighted")
        # One mature install at day 2, four units of total smoothing.
        self.assertAlmostEqual(result.curve[0, 0], .5/5)
        np.testing.assert_allclose(result.credit, [1., 0., 10., 0.])
        self.assertTrue(np.all(result.probability <= 1.))

    def test_km_ties_and_censoring(self):
        # Four at risk initially: one installs and one is censored at age 0.
        data = snapshot([7, 0, 7, 7], [0, -1, 1, -1])
        risk, events, hazard, survival = kaplan_meier(data)
        np.testing.assert_array_equal(risk[0, :3], [4, 2, 1])
        np.testing.assert_array_equal(events[0, :3], [1, 1, 0])
        np.testing.assert_allclose(hazard[0, :3], [.25, .5, 0])
        np.testing.assert_allclose(survival[0, :3], [.75, .375, .375])
        np.testing.assert_allclose(fit(data, "survival").credit, [1., .5, 1., 0.])

    def test_conditional_remaining_mass(self):
        self.assertAlmostEqual(remaining(.2, .5), .1/.9)
        self.assertAlmostEqual(remaining(.2, 1.), 0.)
        self.assertAlmostEqual(remaining(.2, 0.), .2)

    def test_joint_posterior_matches_pmf(self):
        data = snapshot([7, 7, 0, 3, 6, 7], [7, -1, -1, -1, -1, 0])
        result = fit(data, "joint")
        np.testing.assert_allclose(result.curve.sum(axis=1), 1.)
        self.assertTrue(np.all(result.curve > 0.))
        p = result.probability[0]
        self.assertTrue(0 < p < 1)
        for k in (2, 3, 4):
            age = data.age[k]
            pmf = result.curve[CATEGORY[data.group[k]]]
            numer = p * pmf[age+1:].sum()
            self.assertAlmostEqual(result.credit[k], numer/(1.-p+numer))
        self.assertTrue(result.credit[2] > result.credit[3] > result.credit[4] > 0.)

    def test_joint_equals_naive_with_full_followup(self):
        data = snapshot([7]*6, [0, 7, 3, -1, -1, -1])
        naive = fit(data, "naive")
        for method in METHODS:
            result = fit(data, method)
            np.testing.assert_allclose(result.credit, naive.credit)
            if method != "survival":
                np.testing.assert_allclose(result.probability, naive.probability, atol=1e-7)


class TestDailyLearning(unittest.TestCase):
    def test_future_and_out_of_sequence_rejected(self):
        i = click(1)
        with self.assertRaises(ValueError):
            History().advance(1, [i], [Feedback(i, 2, 1)])
        with self.assertRaises(ValueError):
            History().advance(1, [click(2, 2)], [])
        with self.assertRaises(ValueError):
            History().advance(2, [], [])
        with self.assertRaises(ValueError):
            simulate(DelayedTS("joint"), mode="same_day")

    def test_pending_credit_is_replaced(self):
        policy = DelayedTS("joint")
        i = click(1)
        policy.observe_day(1, [i, click(2, clicked=False)], [])
        self.assertTrue(0 < policy.b[0] < 1)
        policy.observe_day(2, [], [Feedback(i, 2, 1)])
        x = features(USER)[0]
        np.testing.assert_allclose(policy.b, x)
        np.testing.assert_allclose(policy.gram, np.eye(DIM) + 2*np.outer(x, x))

    def test_window_opens_only_on_day_eight(self):
        policy = DelayedLinUCB("mature")
        i = click(1)
        policy.observe_day(1, [i], [Feedback(i, 1, 1)])
        for day in range(2, WINDOW+1):
            policy.observe_day(day, [], [])
        np.testing.assert_array_equal(policy.gram, np.eye(DIM))
        policy.observe_day(WINDOW+1, [], [])
        np.testing.assert_array_equal(policy.b, features(USER)[0])

    def test_all_methods_converge_to_exact_observed_ridge_after_drain(self):
        for model in (DelayedLinUCB, DelayedTS):
            for method in METHODS:
                with self.subTest(model=model, method=method):
                    policy = model(method, ridge=2.)
                    run = simulate(policy, days=4, per_day=125, seed=4)
                    x = np.array([features(f.impression.context)[INDEX[f.impression.ad]]
                                  for f in run.feedback])
                    y = np.array([f.installed for f in run.feedback])
                    direct = np.linalg.solve(2*np.eye(DIM) + x.T @ x, x.T @ y)
                    np.testing.assert_allclose(policy.theta, direct, atol=1e-12)
                    self.assertFalse(policy.history.snapshot().pending.any())
                    self.assertEqual(run.daily[-1].pending, 0)


class TestPhaseThreeEvaluation(unittest.TestCase):
    def test_phase_one_clicks_and_daily_credit(self):
        examples = {(r["request_id"], r["day"]): r for r in walkthrough()}
        self.assertEqual(len(examples), 16)
        pending = examples[981, 1]
        self.assertEqual(pending["status"], "pending")
        self.assertTrue(0 < pending["joint"] < 1)
        self.assertIsNone(pending["mature"])
        self.assertEqual(examples[981, 3]["joint"], 1.)
        self.assertGreater(examples[981, 3]["weighted"], 1.)
        for method in METHODS:
            self.assertAlmostEqual(examples[981, 8][method], 1.)
            self.assertAlmostEqual(examples[18, 8][method], 0.)

    def test_prediction_metrics(self):
        scores, bins = prediction_metrics(np.array([1., 0.]), np.array([.5, .5]))
        self.assertAlmostEqual(scores["log_loss"], np.log(2.))
        self.assertAlmostEqual(scores["brier"], .25)
        self.assertAlmostEqual(scores["ece"], 0.)
        self.assertEqual(len(bins), 1)
        with self.assertRaises(ValueError):
            prediction_metrics(np.array([]), np.array([]))

    def test_temporal_validation_ignores_hidden_labels(self):
        run = simulate(UniformRandom(), days=4, per_day=500, seed=8)
        with patch("adlab.delay.evaluation.simulate", return_value=run):
            scores, bins, diagnostics, _ = forecast(8, 3, 1, 500)
            # Change every held-out click label. None may change the forecasts.
            run.feedback = [
                Feedback(f.impression, f.observed_day, 1-f.installed)
                if f.impression.day == 4 and f.impression.clicked else f
                for f in run.feedback]
            changed, _, after, _ = forecast(8, 3, 1, 500)
        self.assertEqual(diagnostics, after)
        self.assertEqual(len({s["clicks"] for s in scores}), 1)
        for a, b in zip(scores, changed):
            self.assertEqual(a["predicted"], b["predicted"])
            self.assertAlmostEqual(a["actual"] + b["actual"], 1.)
            self.assertEqual(sum(r["clicks"] for r in bins if r["method"] == a["method"]),
                             a["clicks"])

    def test_bootstrap_joins_by_seed(self):
        def row(method, seed, value):
            return dict(policy="LinUCB", method=method, seed=seed, ipm=value,
                        regret=0., installs=0, expected_ipm=0., best_pct=0.)
        rows = [row("wait", 0, 5.), row("wait", 1, 8.),
                row("naive", 1, 9.), row("naive", 0, 6.)]
        _, paired = summarize(dict(predictions=[], runs=rows), 2)
        r = paired[0]
        self.assertEqual((r["diff"], r["lo"], r["hi"]), (1., 1., 1.))


if __name__ == "__main__":
    unittest.main()
