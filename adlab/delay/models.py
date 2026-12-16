"""Estimators for P(install by day 7 | click, features). NumPy only."""
from dataclasses import dataclass

import numpy as np

from ..world import INTERESTS, WINDOW
from .data import CATEGORY, DAYS, DESIGN, GROUPS, Snapshot

METHODS = ("naive", "mature", "weighted", "survival", "joint")
PRIOR = np.array([np.log(.1 / .9), 0., 0.])
RIDGE = 1.
PSEUDOCOUNT = .5
MAX_EM_STEPS = 30


def sigmoid(logit):
    return np.exp(-np.logaddexp(0., -logit))


def loss_gradient(theta, totals, wins):
    """Sum of binomial log losses with an L2 penalty around a weak prior."""
    z = DESIGN @ theta
    offset = theta - PRIOR
    loss = totals @ np.logaddexp(0., z) - wins @ z + RIDGE * (offset @ offset) / 2
    gradient = DESIGN.T @ (totals * sigmoid(z) - wins) + RIDGE * offset
    return loss, gradient


def logistic(totals, wins, initial=PRIOR):
    """Full-batch gradient descent on grouped data with a fixed matrix step.

    Since p*(1-p) <= 1/4, the matrix below bounds the Hessian everywhere.
    It is only 3 by 3. No tuning on the test days is needed.
    """
    bound = .25 * (DESIGN.T * totals) @ DESIGN + RIDGE * np.eye(len(PRIOR))
    step = np.linalg.inv(bound)
    theta = initial.copy()
    for _ in range(80):
        _, grad = loss_gradient(theta, totals, wins)
        delta = step @ grad
        theta -= delta
        if np.max(np.abs(delta)) < 1e-8:
            break
    return theta


def counts(groups, weights=None):
    return np.bincount(groups, weights=weights, minlength=GROUPS).astype(float)


def delay_histogram(data, mask):
    """Counts of observed event times in each ad category."""
    hist = np.full((len(INTERESTS), len(DAYS)), PSEUDOCOUNT)
    np.add.at(hist, (CATEGORY[data.group[mask]], data.delay[mask]), 1.)
    return hist


def normalize(hist):
    return hist / hist.sum(axis=1, keepdims=True)


def kaplan_meier(data):
    """Risk includes everyone observed through the start of day d.

    An event removes its click after d. Right censoring is at the END of d.
    Empty risk sets leave the last survival estimate unchanged.
    """
    end = np.where(data.positive, data.delay, data.age)
    exits = np.zeros((GROUPS, len(DAYS)))
    events = np.zeros_like(exits)
    np.add.at(exits, (data.group, end), 1)
    np.add.at(events, (data.group[data.positive], data.delay[data.positive]), 1)
    risk = exits[:, ::-1].cumsum(axis=1)[:, ::-1]
    hazard = np.divide(events, risk, out=np.zeros_like(events), where=risk > 0)
    survival = np.cumprod(1. - hazard, axis=1)
    return risk, events, hazard, survival


def remaining(probability, cdf):
    """Conditional probability of a future install given no event through age."""
    tail = probability * np.maximum(0., 1. - cdf)
    return tail / np.maximum(1. - probability * cdf, 1e-15)


@dataclass(frozen=True)
class Estimate:
    # Predictions for a new click, then reward contributions for past clicks.
    probability: np.ndarray
    credit: np.ndarray
    # Conditional delay PMF for weighted/joint, or KM survival for survival.
    curve: np.ndarray | None = None


def joint_model(data, totals, wins):
    """EM for incidence (logistic) and event time given conversion (categorical).

    A click without an event by age a has likelihood 1 - p F(a).
    The E-step distributes missing event mass only over strictly future days.
    Aggregate pending clicks by category, feature group and age for speed.
    """
    hist = delay_histogram(data, data.positive)
    pmf = normalize(hist)
    pending = data.pending
    unresolved = np.zeros((GROUPS, WINDOW + 1))
    np.add.at(unresolved, (data.group[pending], data.age[pending]), 1.)
    theta = logistic(totals, wins)
    for _ in range(MAX_EM_STEPS):
        p = sigmoid(DESIGN @ theta)
        cdf = pmf.cumsum(axis=1)[CATEGORY]
        # For t > a each pending row contributes p*f(t)/(1 - p*F(a)).
        factor = unresolved * p[:, None] / np.maximum(1. - p[:, None] * cdf, 1e-15)
        earlier = np.zeros_like(factor)
        earlier[:, 1:] = factor[:, :-1].cumsum(axis=1)
        expected = earlier * pmf[CATEGORY]
        next_hist = hist.copy()
        np.add.at(next_hist, CATEGORY, expected)
        new_pmf = normalize(next_hist)
        new_theta = logistic(totals, wins + expected.sum(axis=1), theta)
        change = max(np.abs(new_pmf - pmf).max(), np.abs(new_theta - theta).max())
        theta, pmf = new_theta, new_pmf
        if change < 1e-6:
            break

    p = sigmoid(DESIGN @ theta)
    credit = data.positive.astype(float)
    g = data.group[pending]
    credit[pending] = remaining(p[g], pmf.cumsum(axis=1)[CATEGORY[g], data.age[pending]])
    return Estimate(p, credit, pmf)


def fit(data: Snapshot, method: str) -> Estimate:
    """Refit at one cutoff. Never retain provisional credits across cutoffs."""
    totals = counts(data.group)
    credit = data.positive.astype(float)
    wins = counts(data.group, credit)
    if method == "naive":
        return Estimate(sigmoid(DESIGN @ logistic(totals, wins)), credit)
    if method == "mature":
        keep = data.mature
        credit[~keep] = 0.
        theta = logistic(counts(data.group[keep]), counts(data.group, credit))
        return Estimate(sigmoid(DESIGN @ theta), credit)
    if method == "weighted":
        # Only mature positive cohorts can give an unbiased histogram of delays.
        pmf = normalize(delay_histogram(data, data.mature & data.positive))
        visible = pmf.cumsum(axis=1)[CATEGORY[data.group], data.age]
        credit /= visible
        # The inverse-CDF total can exceed the sample size in small cells.
        corrected = np.minimum(counts(data.group, credit), totals)
        return Estimate(sigmoid(DESIGN @ logistic(totals, corrected)), credit, pmf)
    if method == "survival":
        _, _, _, survival = kaplan_meier(data)
        p = 1. - survival[:, -1]
        p[totals == 0] = sigmoid(PRIOR[0])
        pending = data.pending
        g = data.group[pending]
        through_age = survival[g, data.age[pending]]
        credit[pending] = 1. - survival[g, -1] / np.maximum(through_age, 1e-15)
        return Estimate(p, credit, survival)
    if method == "joint":
        return joint_model(data, totals, wins)
    raise ValueError(f"Unknown estimator: {method}")
