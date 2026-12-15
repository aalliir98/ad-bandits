"""Batch decisions with rare conversions and arm-dependent reporting delays."""
import numpy as np

RATES = np.array([[.014, .009, .004], [.004, .011, .018]])
LAGS = np.array([5, 1, 7])
POLICIES = ("random", "day_one", "mature")


def simulate(policy, seed, days=60, traffic=2000):
    env, learner = (np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(2))
    wins = np.ones_like(RATES)
    losses = np.full_like(RATES, 99.)
    pending = {}
    installs = regret = 0
    for day in range(days):
        if day in pending:
            yes, no = pending.pop(day)
            wins += yes
            losses += no
        segment = env.integers(2, size=traffic)
        draw = env.random(traffic)
        if policy == "random":
            arm = learner.integers(3, size=traffic)
        else:
            arm = learner.beta(wins[segment], losses[segment]).argmax(axis=1)
        p = RATES[segment, arm]
        outcome = draw < p
        installs += outcome.sum()
        regret += (RATES[segment].max(axis=1) - p).sum()
        # The learner only receives labels for the chosen ad after the cutoff.
        window = 1 if policy == "day_one" else int(LAGS.max())
        visible = outcome & (LAGS[arm] <= window)
        counts = np.zeros_like(RATES)
        positives = counts.copy()
        np.add.at(counts, (segment, arm), 1)
        np.add.at(positives, (segment, arm), visible)
        pending[day + window] = positives, counts - positives
    return installs * 1000 / (days * traffic), regret


if __name__ == "__main__":
    for name in POLICIES:
        runs = np.array([simulate(name, seed) for seed in range(20)])
        print(name, "installs/1k, expected regret:", runs.mean(0).round(2),
              "run SD:", runs.std(0, ddof=1).round(2))
