"""Two separate estimands: next-day post-click risk and online install yield."""
from collections import defaultdict

import numpy as np

from ..evaluation.benchmark import measure
from ..experiment import UniformRandom, simulate
from ..metrics import Oracle
from ..policies import ContextualTS, LinUCB
from ..world import INTERESTS, WINDOW
from .data import DAYS, History, group
from .models import METHODS, fit, kaplan_meier
from .policies import DelayedLinUCB, DelayedTS

# Boundaries are fixed before evaluating the held-out clicks.
BINS = np.array([0., .05, .10, .15, .20, .25, .30, .40, .50, .75, 1.])
LEARNERS = {"ContextualTS": (ContextualTS, DelayedTS), "LinUCB": (LinUCB, DelayedLinUCB)}


def walkthrough():
    """Revisit the two phase-one clicks. This example is outside the benchmark."""
    run = simulate(UniformRandom(), days=WINDOW+1, per_day=1000, seed=42)
    history, rows = History(), []
    for day in range(1, WINDOW+2):
        history.advance(day, [i for i in run.impressions if i.day == day],
                        [f for f in run.feedback if f.observed_day == day])
        data = history.snapshot()
        estimates = {m: fit(data, m) for m in METHODS}
        for request_id in (18, 981):
            # The example IDs refer to the default phase-one random stream.
            if request_id not in history.clicks:
                continue
            k = history.clicks[request_id]
            row = dict(day=day, request_id=request_id, age=data.age[k],
                       status="pending" if data.pending[k] else
                       ("installed" if data.positive[k] else "expired"))
            for m, result in estimates.items():
                row[m] = None if m == "mature" and not data.mature[k] else result.credit[k]
            rows.append(row)
    return rows


def prediction_metrics(y, probability):
    if not len(y):
        raise ValueError("No validation clicks. Increase --per-day or --test-days.")
    p = np.clip(probability, 1e-12, 1. - 1e-12)
    loss = -np.mean(y * np.log(p) + (1. - y) * np.log1p(-p))
    brier = np.mean((y - p)**2)
    bins = np.searchsorted(BINS[1:-1], p, side="right")
    table = []
    error = 0.
    for k in range(len(BINS) - 1):
        mask = bins == k
        if not mask.any():
            continue
        actual = int(y[mask].sum())
        predicted = float(p[mask].sum())
        error += abs(actual - predicted)
        table.append(dict(left=BINS[k], right=BINS[k+1], clicks=int(mask.sum()),
                          actual=actual, predicted=predicted))
    metrics = dict(log_loss=loss, brier=brier, ece=error/len(y),
                   predicted=p.mean(), actual=y.mean(), clicks=len(y))
    return metrics, table


def example_curves(data, estimates):
    """Export a training-only KM risk table and category delay distributions."""
    risk, events, hazard, survival = kaplan_meier(data)
    km, delays = [], []
    for g, row in enumerate(risk):
        for d in DAYS:
            km.append(dict(category=INTERESTS[g//4], match=int(bool(g & 2)), device_fit=g & 1,
                           age=d, risk=int(row[d]), events=int(events[g, d]),
                           hazard=hazard[g, d], survival=survival[g, d]))
    for method in ("weighted", "joint"):
        for category, row in zip(INTERESTS, estimates[method].curve):
            for d, cdf in enumerate(row.cumsum()):
                delays.append(dict(method=method, category=category, age=d, pmf=row[d], cdf=cdf))
    return km, delays


def forecast(seed, train_days, test_days, per_day):
    """Walk forward on one common random-policy stream, scoring only after follow-up."""
    run = simulate(UniformRandom(), days=train_days+test_days, per_day=per_day, seed=seed)
    impressions, arrivals = defaultdict(list), defaultdict(list)
    for i in run.impressions:
        impressions[i.day].append(i)
    for f in run.feedback:
        arrivals[f.observed_day].append(f)

    history = History()
    ids, predictions, diagnostics = [], defaultdict(list), []
    examples = None
    for day in range(1, train_days + test_days):
        history.advance(day, impressions[day], arrivals[day])
        if day < train_days:
            continue
        data = history.snapshot()
        estimates = {method: fit(data, method) for method in METHODS}
        if seed == 0 and day == train_days:
            examples = example_curves(data, estimates)
        # Forecast at click time, before knowing even same-day conversions.
        tomorrow = [i for i in impressions[day+1] if i.clicked]
        ids.extend(i.request_id for i in tomorrow)
        groups = np.array([group(i.context, i.ad) for i in tomorrow], dtype=int)
        for method, estimate in estimates.items():
            predictions[method].extend(estimate.probability[groups])
            diagnostics.append(dict(seed=seed, cutoff=day, method=method,
                                    training_clicks=len(data.group), pending=int(data.pending.sum()),
                                    known=int(data.positive.sum()), total_credit=estimate.credit.sum(),
                                    test_day=day+1, test_clicks=len(tomorrow)))

    # No final-label dictionary is passed to the estimators.
    labels = {f.impression.request_id: f.installed for f in run.feedback}
    y = np.array([labels[i] for i in ids])
    scores, reliability = [], []
    for method in METHODS:
        metrics, bins = prediction_metrics(y, np.asarray(predictions[method]))
        scores.append(dict(seed=seed, method=method, **metrics))
        reliability.extend(dict(seed=seed, method=method, **row) for row in bins)
    return scores, reliability, diagnostics, examples


def online(seed, days, per_day):
    """Replay phase-two controls on the same worlds as the new daily policies."""
    scores, curves = [], []
    trials = [("Oracle", "oracle", Oracle(), "delayed")]
    for name, (original, corrected) in LEARNERS.items():
        trials.extend([(name, "wait", original(), "delayed"),
                       (name, "same_day", original(), "same_day")])
        trials.extend((name, m, corrected(m), "delayed") for m in METHODS)
    for name, method, policy, mode in trials:
        run = simulate(policy, days=days, per_day=per_day, seed=seed, mode=mode)
        final, daily = measure(run, days)
        key = dict(seed=seed, policy=name, method=method)
        scores.append(dict(**key, **{k: final[k] for k in
                           ("ipm", "regret", "installs", "expected_ipm", "best_pct")}))
        curves.extend(dict(**key, day=r["day"], ipm=r["ipm"], regret=r["regret"])
                      for r in daily)
    return scores, curves
