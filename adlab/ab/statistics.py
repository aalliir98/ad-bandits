"""Use independent trial pairs as units of inference for adaptive learners."""
from collections import defaultdict
from math import ceil, sqrt
from statistics import NormalDist

import numpy as np

from ..evaluation.benchmark import interval

BOOTSTRAPS = 10000
SWAPS = 19999
ALPHA = .05
POWER = .80
ANALYSIS_SEED = 501


def sample_size(baseline, lift, alpha=ALPHA, power=POWER):
    """Approximate n per arm for two fixed Bernoulli rates and equal allocation."""
    target = baseline * (1 + lift)
    if not (0 < baseline < target < 1 and 0 < alpha < .5 and .5 < power < 1):
        raise ValueError("Check baseline, positive relative lift, alpha and power")
    avg = (baseline + target) / 2
    normal = NormalDist()
    null = normal.inv_cdf(1-alpha/2) * sqrt(2*avg*(1-avg))
    alt = normal.inv_cdf(power) * sqrt(baseline*(1-baseline) + target*(1-target))
    return ceil(((null + alt) / (target - baseline))**2)


def swap_pvalue(diffs, rng):
    """Two-sided test under exchangeable arms. Swap entire trajectories."""
    diffs = np.asarray(diffs, dtype=float)
    if diffs.ndim != 1 or len(diffs) < 2 or not np.isfinite(diffs).all():
        raise ValueError("Expected at least two finite differences")
    n = len(diffs)
    threshold = abs(diffs.sum()) - 1e-12
    if n <= 14:
        masks = np.arange(2**n)[:, None] >> np.arange(n) & 1
        return float(np.mean(abs(((2*masks-1)*diffs).sum(axis=1)) >= threshold))
    extreme = 0
    for start in range(0, SWAPS, 500):
        masks = rng.integers(2, size=(min(500, SWAPS-start), n))
        extreme += np.count_nonzero(abs(((2*masks-1)*diffs).sum(axis=1)) >= threshold)
    return (extreme + 1) / (SWAPS + 1)


def summarize(rows):
    groups = defaultdict(dict)
    for r in rows:
        key = r["test"], r["seed"]
        if r["arm"] in groups[key]:
            raise ValueError("Duplicate arm")
        groups[key][r["arm"]] = r
    pairs = defaultdict(list)
    for (test, seed), pair in sorted(groups.items()):
        if set(pair) != {"A", "B"} or pair["A"]["n"] != pair["B"]["n"]:
            raise ValueError(f"Unpaired or unequal arms in {test} seed {seed}")
        pairs[test].append((pair["A"], pair["B"]))
    result = []
    for test, trials in pairs.items():
        n = len(trials)
        if n < 2:
            raise ValueError("At least two independent trials required")
        rng = np.random.default_rng(ANALYSIS_SEED)
        indices = rng.integers(n, size=(BOOTSTRAPS, n))
        for metric in ("ipm", "ctr_pct", "stop_ipm"):
            a, b = np.array([(l[metric], r[metric]) for l, r in trials]).T
            diff, sd, lo, hi = interval(b-a, indices)
            # Only mature IPM is tested. Stop-day and CTR contrasts are descriptive.
            p = swap_pvalue(b-a, rng) if metric == "ipm" else None
            result.append(dict(test=test, metric=metric, trials=n, a=a.mean(), b=b.mean(),
                               delta=diff, lift_pct=100*diff/a.mean() if a.mean() else None,
                               sd=sd, low=lo, high=hi, p_value=p))
    return result


def mean_curves(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["test"], row["day"], row["arm"]].append(row)
    keys = ("n", "clicks", "installs", "pending", "ipm", "ctr_pct")
    return [dict(test=test, day=day, arm=arm,
                 **{k: np.mean([r[k] for r in observations]) for k in keys})
            for (test, day, arm), observations in sorted(groups.items())]
