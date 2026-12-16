"""Daily snapshots built exclusively from released impressions and feedback."""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from ..features import DIM, features
from ..policies.classic import INDEX
from ..world import ADS, INTERESTS, WINDOW

# Four match patterns in each ad category. The conversion regression shares
# coefficients across categories. Delay estimates can differ by category.
GROUPS = 4 * len(INTERESTS)
CATEGORY = np.arange(GROUPS) // 4
DESIGN = np.array([[1., 1. if g & 2 else -1., 1. if g & 1 else -1.]
                   for g in range(GROUPS)])
DAYS = np.arange(WINDOW + 1)


@lru_cache(maxsize=864)
def group(context, ad):
    item = ADS[INDEX[ad]]
    return (4 * INTERESTS.index(item.category)
            + 2 * (context.interest == item.category)
            + int(context.device == item.preferred_device))


@dataclass(frozen=True)
class Snapshot:
    """One row per click. A delay of -1 means no installation observed yet."""
    group: np.ndarray
    age: np.ndarray
    delay: np.ndarray
    x: np.ndarray

    @property
    def positive(self):
        return self.delay >= 0

    @property
    def mature(self):
        return self.age == WINDOW

    @property
    def pending(self):
        return ~self.positive & ~self.mature


class History:
    """Keep enough information to revise earlier decisions, without future labels."""

    def __init__(self):
        self.day = 0
        self.clicks = {}
        self.groups = []
        self.days = []
        self.delays = []
        self.rows = []

    def advance(self, day, impressions, feedback):
        if day != self.day + 1:
            raise ValueError("Expected the next day")
        self.day = day
        for i in impressions:
            if i.day != day:
                raise ValueError("Impression outside the current day")
            if i.clicked:
                self.clicks[i.request_id] = len(self.groups)
                self.groups.append(group(i.context, i.ad))
                self.days.append(day)
                self.delays.append(-1)
                self.rows.append(features(i.context)[INDEX[i.ad]])
        for f in feedback:
            if f.observed_day != day:
                raise ValueError("Feedback outside the current day")
            if f.installed:
                k = self.clicks[f.impression.request_id]
                delay = day - self.days[k]
                if not 0 <= delay <= WINDOW or self.delays[k] >= 0:
                    raise ValueError("Invalid or duplicate install")
                self.delays[k] = delay

    def snapshot(self):
        age = np.minimum(WINDOW, self.day - np.asarray(self.days, dtype=int))
        return Snapshot(np.asarray(self.groups, dtype=int), age,
                        np.asarray(self.delays, dtype=int), np.asarray(self.rows).reshape(-1, DIM))
