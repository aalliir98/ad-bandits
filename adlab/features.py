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
        category = context.interest == ad.category
        device = context.device == ad.preferred_device
        rows.append((1, category, device, category and device, context.hour >= 18))
    x = np.asarray(rows, dtype=float)
    x.flags.writeable = False
    return x
