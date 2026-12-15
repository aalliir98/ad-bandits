import unittest

import numpy as np

from adlab.experiment import Feedback, Impression, MODES, UniformRandom, simulate
from adlab.features import DIM, features
from adlab.metrics import Oracle, rates, regret
from adlab.policies import (Greedy, EpsilonGreedy, UCB1, ThompsonSampling, LinUCB,
                            ContextualTS)
from adlab.evaluation.benchmark import POLICIES, interval, measure
from adlab.world import ADS, Context, WINDOW

USER = Context("games", "android", 11)


def event(k, reward):
    return Feedback(Impression(1, 1, USER, ADS[k].name, 1., True), 2, reward)


class TestBandits(unittest.TestCase):
    def test_equal_probabilities_then_greedy_ties(self):
        p = Greedy()
        np.testing.assert_allclose(p.distribution(USER, ADS), np.ones(6)/6)
        p.observe(event(0, 1))
        p.observe(event(3, 1))
        self.assertEqual(p.distribution(USER, ADS), [.5, 0, 0, .5, 0, 0])
        p.observe(event(3, 0))
        self.assertEqual(p.means[3], .5)
        self.assertEqual(p.distribution(USER, ADS), [1, 0, 0, 0, 0, 0])

    def test_epsilon_mixture(self):
        for epsilon in (0., .1, 1.):
            p = EpsilonGreedy(epsilon)
            p.observe(event(1, 1))
            weights = p.distribution(USER, ADS)
            self.assertAlmostEqual(sum(weights), 1)
            self.assertAlmostEqual(weights[1], 1-epsilon+epsilon/6)
            self.assertAlmostEqual(weights[0], epsilon/6)
        with self.assertRaises(ValueError):
            EpsilonGreedy(1.1)

    def test_ucb_prioritizes_unseen_then_uncertain(self):
        p = UCB1()
        for k in range(5):
            p.observe(event(k, 0))
        self.assertEqual(p.distribution(USER, ADS)[5], 1.)
        p.observe(event(5, 0))
        p.observe(event(5, 0))
        self.assertEqual(p.distribution(USER, ADS)[5], 0.)

    def test_beta_posterior(self):
        p = ThompsonSampling(1, 1)
        p.observe(event(0, 1))
        p.observe(event(0, 0))
        p.observe(event(0, 1))
        self.assertAlmostEqual(p.means[0], 3/5)
        draws = []
        class Recorder:
            def beta(self, a, b):
                draws.append((a, b))
                return a / (a + b)
        self.assertEqual(p.sample(USER, ADS, Recorder()), 0)
        self.assertEqual(draws[0], (3, 2))
        self.assertEqual(draws[1], (1, 1))

    def test_linear_update_matches_direct_ridge(self):
        for model in (LinUCB(ridge=2), ContextualTS(ridge=2)):
            x = features(USER)
            y = np.array([1, 0, 1, 0, 0, 0])
            for k, reward in enumerate(y):
                model.observe(event(k, reward))
            a = 2*np.eye(DIM) + x.T @ x
            np.testing.assert_allclose(model.inverse, np.linalg.inv(a), atol=1e-12)
            np.testing.assert_allclose(model.theta, np.linalg.solve(a, x.T @ y), atol=1e-12)

    def test_oracle_and_features(self):
        for hour in (8, 21):
            for k, ad in enumerate(ADS):
                user = Context(ad.category, ad.preferred_device, hour)
                self.assertEqual(Oracle().distribution(user, ADS)[k], 1.)
                self.assertEqual(regret(user, k), 0.)
                self.assertGreater(regret(user, (k+1)%6), 0.)
                self.assertEqual(features(user)[k].tolist(), [1, 1, 1, 1, 1 if hour>=18 else -1])
                self.assertLess(max(rates(user)), 1.)

    def test_equal_initial_ucb_bonus(self):
        for ad in ADS:
            user = Context(ad.category, ad.preferred_device, 7)
            np.testing.assert_allclose(LinUCB().distribution(user, ADS), np.ones(6)/6)

    def test_contextual_ts_can_select_both_identical_rows(self):
        rng = np.random.default_rng(42)
        p = ContextualTS()
        selected = {p.sample(USER, ADS, rng) for _ in range(500)}
        self.assertEqual(selected, set(range(6)))


class TestTiming(unittest.TestCase):
    def test_when_updates_become_visible(self):
        class Spy(UniformRandom):
            def __init__(self):
                self.seen = 0
                self.counts = []

            def observe(self, feedback):
                self.seen += 1

            def distribution(self, context, ads):
                self.counts.append(self.seen)
                return super().distribution(context, ads)

        for mode in MODES:
            p = Spy()
            run = simulate(p, mode=mode, seed=42, days=2, per_day=1000)
            self.assertEqual(p.seen, 2000)
            if mode == "immediate":
                self.assertEqual(p.counts, list(range(2000)))
            if mode == "same_day":
                self.assertEqual(p.counts, [0]*1000 + [1000]*1000)
            if mode == "delayed":
                self.assertEqual(p.counts[1000], 1000-run.daily[0].pending)
                self.assertLess(p.counts[1000], 1000)
                self.assertEqual(len(run.daily), 2 + WINDOW)
        with self.assertRaises(ValueError):
            simulate(Spy(), mode="invalid")

    def test_baselines_identical_after_drain(self):
        for policy in (UniformRandom, Oracle):
            curves = []
            for mode in MODES:
                run = simulate(policy(), mode=mode, days=2, per_day=500)
                result, curve = measure(run, 2)
                curves.append(curve)
                self.assertEqual(result["installs"], sum(f.installed for f in run.feedback))
                if policy is Oracle:
                    self.assertEqual(result["regret"], 0.)
                    self.assertEqual(result["best_pct"], 100.)
            self.assertEqual(curves[0], curves[1])
            self.assertEqual(curves[0], curves[2])

    def test_all_policies_reproducible_and_paired(self):
        for mode in MODES:
            baseline = None
            for name, factory in POLICIES.items():
                with self.subTest(mode=mode, policy=name):
                    args = dict(mode=mode, days=3, per_day=40, seed=23)
                    run = simulate(factory(), **args)
                    self.assertEqual(run, simulate(factory(), **args))
                    contexts = [i.context for i in run.impressions]
                    baseline = baseline or contexts
                    self.assertEqual(baseline, contexts)
                    self.assertEqual(len(run.feedback), 120)
                    for i in run.impressions:
                        if name in ("ContextualTS", "Thompson"):
                            self.assertIsNone(i.propensity)
                        else:
                            self.assertTrue(0 < i.propensity <= 1)
                    result, _ = measure(run, 3)
                    self.assertAlmostEqual(sum(result["share_"+a.name] for a in ADS), 100.)
                    self.assertGreaterEqual(result["regret"], 0.)

    def test_bootstrap_constant_contrast(self):
        self.assertEqual(interval([2., 2.], np.array([[0, 0], [1, 0], [0, 1]])),
                         (2., 0., 2., 2.))
