"""Non-contextual policies for binary rewards and the fixed six-ad catalog."""
from math import log, sqrt

from ..world import ADS

INDEX = {ad.name: k for k, ad in enumerate(ADS)}


def winners(scores):
    """Split probability uniformly over tied maxima, including cold starts."""
    best = max(scores)
    p = 1.0 / sum(x == best for x in scores)
    return [p if x == best else 0.0 for x in scores]


class Estimates:
    def __init__(self):
        self.counts = [0] * len(ADS)
        self.wins = [0] * len(ADS)
        self.means = [0.0] * len(ADS)

    def observe(self, feedback):
        k = INDEX[feedback.impression.ad]
        self.counts[k] += 1
        self.wins[k] += feedback.installed
        self.means[k] = self.wins[k] / self.counts[k]

    def off_greedy(self, index):
        return self.means[index] < max(self.means)


class Greedy(Estimates):
    def distribution(self, context, ads):
        return winners(self.means)


class EpsilonGreedy(Greedy):
    def __init__(self, epsilon=.1):
        super().__init__()
        if not 0 <= epsilon <= 1:
            raise ValueError("epsilon must be in [0, 1]")
        self.epsilon = epsilon

    def distribution(self, context, ads):
        e = self.epsilon
        return [(1 - e) * p + e / len(ads) for p in winners(self.means)]


class UCB1(Greedy):
    def distribution(self, context, ads):
        # t counts fully observed results. Cold arms take priority.
        if 0 in self.counts:
            return winners([n == 0 for n in self.counts])
        bonus = 2 * log(1 + sum(self.counts))
        return winners([m + sqrt(bonus / n) for m, n in zip(self.means, self.counts)])


class ThompsonSampling(Estimates):
    """Exact independent Beta draws. Log no marginal propensity for a sampled arm."""
    def __init__(self, alpha=1., beta=99.):
        super().__init__()
        if min(alpha, beta) <= 0:
            raise ValueError("Beta parameters must be positive")
        self.alpha, self.beta = alpha, beta
        self.means = [alpha / (alpha + beta)] * len(ADS)

    def observe(self, feedback):
        super().observe(feedback)
        k = INDEX[feedback.impression.ad]
        self.means[k] = (self.alpha + self.wins[k]) / (
            self.alpha + self.beta + self.counts[k])

    def sample(self, context, ads, rng):
        scores = [rng.beta(self.alpha + w, self.beta + n - w)
                  for n, w in zip(self.counts, self.wins)]
        return scores.index(max(scores))
