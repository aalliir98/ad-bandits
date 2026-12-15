"""Evaluation only. No learner sees counterfactual rates."""
from functools import lru_cache

from .policies.classic import winners
from .world import ADS, probabilities


@lru_cache(maxsize=144)
def rates(context):
    return tuple(p * q for p, q in (probabilities(context, ad) for ad in ADS))


def regret(context, index):
    expected = rates(context)
    return max(expected) - expected[index]


class Oracle:
    def distribution(self, context, ads):
        return winners(rates(context))

    def observe(self, feedback):
        pass
