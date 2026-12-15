"""Shared user-ad features using only fields known at decision time."""
from functools import lru_cache

import numpy as np

from .world import ADS, Context

DIM = 5


@lru_cache(maxsize=144)
def features(context: Context):
    """One row per ad. Sharing weights lets rare contexts borrow evidence."""
    rows = []
    for ad in ADS:
        # Effect coding makes every row equally long. With zero-one inputs
        # the initial LinUCB bonus would favor the exact match without data.
        category = 1 if context.interest == ad.category else -1
        device = 1 if context.device == ad.preferred_device else -1
        evening = 1 if context.hour >= 18 else -1
        rows.append((1, category, device, category * device, evening))
    x = np.asarray(rows, dtype=float)
    x.flags.writeable = False
    return x
