"""Rebuild phase-two ridge statistics each night using that night's snapshot."""
from collections import deque

import numpy as np

from ..features import DIM, features
from ..policies import ContextualTS, LinUCB
from ..policies.classic import INDEX
from ..world import WINDOW
from .data import History
from .models import METHODS, fit


class DailyUpdate:
    """Replace provisional rewards. Never learn twice from a single impression."""

    def __init__(self, method, ridge=1., **kwargs):
        if method not in METHODS:
            raise ValueError(f"Unknown estimator: {method}")
        super().__init__(ridge=ridge, **kwargs)
        self.method = method
        self.history = History()
        self.gram = ridge * np.eye(DIM)
        self.waiting = deque()

    def observe_day(self, day, impressions, feedback):
        self.history.advance(day, impressions, feedback)
        # Non-clicks are zeros: they contribute to X'X but never to X'y.
        rows = [features(i.context)[INDEX[i.ad]] for i in impressions]
        x = np.asarray(rows).reshape(-1, DIM)
        gram = x.T @ x
        if self.method == "mature":
            self.waiting.append(gram)
            if len(self.waiting) > WINDOW:
                self.gram += self.waiting.popleft()
        else:
            self.gram += gram
        data = self.history.snapshot()
        estimate = fit(data, self.method)
        self.b = data.x.T @ estimate.credit
        self.inverse = np.linalg.inv(self.gram)
        self.theta = self.inverse @ self.b
        self._factor = None


class DelayedLinUCB(DailyUpdate, LinUCB):
    """Use the original LinUCB selection rule with daily delay correction."""


class DelayedTS(DailyUpdate, ContextualTS):
    """Use the original shared Gaussian Thompson draw with daily correction."""
