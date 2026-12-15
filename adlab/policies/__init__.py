"""Learning policies. Only the evaluation module has access to the oracle."""
from .classic import Greedy, EpsilonGreedy, UCB1, ThompsonSampling
from .linear import LinUCB, ContextualTS

__all__ = ["Greedy", "EpsilonGreedy", "UCB1", "ThompsonSampling", "LinUCB", "ContextualTS"]
