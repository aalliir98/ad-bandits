"""Shared ridge model and Gaussian linear posterior for binary rewards."""
import numpy as np

from ..features import DIM, features
from .classic import INDEX, winners


class Linear:
    def __init__(self, ridge=1.):
        if ridge <= 0:
            raise ValueError("ridge must be positive")
        self.inverse = np.eye(DIM) / ridge
        self.b = np.zeros(DIM)
        self.theta = np.zeros(DIM)
        self._factor = None

    def observe(self, feedback):
        i = feedback.impression
        x = features(i.context)[INDEX[i.ad]]
        # Sherman-Morrison update for A <- A + x x^T.
        v = self.inverse @ x
        self.inverse -= np.outer(v, v) / (1 + x @ v)
        self.b += feedback.installed * x
        self.theta = self.inverse @ self.b
        self._factor = None

    def off_greedy(self, index):
        return bool(self.means[index] < self.means.max() - 1e-12)


class LinUCB(Linear):
    def __init__(self, alpha=.2, ridge=1.):
        super().__init__(ridge)
        if alpha < 0:
            raise ValueError("alpha must be nonnegative")
        self.alpha = alpha

    def distribution(self, context, ads):
        x = features(context)
        self.means = x @ self.theta
        variance = ((x @ self.inverse) * x).sum(axis=1)
        scores = self.means + self.alpha * np.sqrt(variance.clip(min=0))
        return winners(scores.tolist())


class ContextualTS(Linear):
    """Linear Thompson sampling with Gaussian noise as a working approximation."""
    def __init__(self, scale=.1, ridge=1.):
        super().__init__(ridge)
        if scale <= 0:
            raise ValueError("scale must be positive")
        self.scale = scale

    def sample(self, context, ads, rng):
        x = features(context)
        self.means = x @ self.theta
        if self._factor is None:
            self._factor = np.linalg.cholesky(self.inverse)
        # One shared coefficient draw per request, applied to all candidates.
        theta = self.theta + self.scale * (self._factor @ rng.standard_normal(DIM))
        scores = x @ theta
        # Two ads can have identical feature rows. Avoid catalog-order bias.
        tied = np.flatnonzero(scores == scores.max())
        return int(tied[0] if len(tied) == 1 else rng.choice(tied))
