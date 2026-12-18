"""One row per decision, one column per available action."""
from dataclasses import dataclass

import numpy as np

METHODS = ("IPS", "SNIPS", "DM", "DR")


def ratios(reward, propensity, target_chosen):
    """For logs that store only the probability of the selected action."""
    y, p, t = (np.asarray(x, dtype=float) for x in (reward, propensity, target_chosen))
    if y.ndim != 1 or not y.size or p.shape != y.shape or t.shape != y.shape:
        raise ValueError("Expected equally sized nonempty vectors")
    if not np.isin(y, [0, 1]).all():
        raise ValueError("Expected final binary outcomes")
    if not ((p > 0) & (p <= 1)).all():
        raise ValueError("Missing or invalid logged propensity")
    if not ((t >= 0) & (t <= 1)).all():
        raise ValueError("Invalid target probability")
    w = t / p
    if not np.isfinite(w).all():
        raise ValueError("Non-finite importance ratio")
    return w


def diagnostics(weights):
    w = np.asarray(weights, dtype=float)
    total = w.sum()
    return dict(mean_weight=float(w.mean()), max_weight=float(w.max()),
                ess=float(total**2 / (w @ w)) if total else 0.,
                matches=int(np.count_nonzero(w)))


@dataclass(frozen=True)
class Scores:
    weight: np.ndarray
    ips: np.ndarray
    dm: np.ndarray
    dr: np.ndarray

    def estimates(self):
        mass = self.weight.sum()
        return dict(IPS=float(self.ips.mean()),
                    SNIPS=float(self.ips.sum() / mass) if mass else None,
                    DM=float(self.dm.mean()), DR=float(self.dr.mean()))

    def block_intervals(self, blocks, rng, draws=2000):
        """Bootstrap whole days, recomputing the ratio of sums for SNIPS."""
        days, ids = np.unique(blocks, return_inverse=True)
        if len(days) < 2 or ids.shape != self.weight.shape:
            raise ValueError("Need one block per decision and at least two blocks")
        totals = np.column_stack([np.bincount(ids, weights=v) for v in
                                  (None, self.weight, self.ips, self.dm, self.dr)])
        samples = rng.integers(len(days), size=(draws, len(days)))
        n, mass, ips, dm, dr = totals[samples].sum(axis=1).T
        values = [ips/n, ips/mass if mass.min() > 0 else None, dm/n, dr/n]
        return {name: tuple(np.quantile(v, [.025, .975])) if v is not None else (None, None)
                for name, v in zip(METHODS, values)}


def score(action, reward, propensity, logging, target, predictions):
    """Check support against the full logger and use the recorded propensity."""
    a = np.asarray(action)
    y = np.asarray(reward, dtype=float)
    mu, pi, q = (np.asarray(x, dtype=float) for x in (logging, target, predictions))
    if (mu.ndim != 2 or pi.shape != mu.shape or q.shape != mu.shape
            or a.shape != (len(mu),) or a.dtype.kind not in "iu"
            or (a < 0).any() or (a >= mu.shape[1]).any()):
        raise ValueError("Expected valid action indices and matching decision matrices")
    for policy in (mu, pi):
        if not (((policy >= 0) & (policy <= 1)).all()
                and np.allclose(policy.sum(axis=1), 1., atol=1e-10, rtol=0)):
            raise ValueError("Invalid policy distribution")
    if ((pi > 0) & (mu == 0)).any():
        raise ValueError("Target places mass outside logging support")
    if not ((q >= 0) & (q <= 1)).all():
        raise ValueError("Reward predictions must be probabilities")
    chosen = np.arange(len(a)), a
    w = ratios(y, propensity, pi[chosen])
    if not np.allclose(mu[chosen], propensity, atol=0, rtol=1e-9):
        raise ValueError("Logged propensity disagrees with logging policy")
    direct = (pi * q).sum(axis=1)
    return Scores(w, w * y, direct, direct + w * (y - q[chosen]))
