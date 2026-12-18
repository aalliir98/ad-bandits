"""Learn on one stream. Evaluate fixed snapshots on a fresh stream."""
from dataclasses import dataclass
from itertools import product

import numpy as np

from ..delay.data import DESIGN, group
from ..delay.models import counts, logistic, sigmoid
from ..experiment import UniformRandom, simulate
from ..metrics import rates
from ..policies import ContextualTS, LinUCB
from ..policies.classic import INDEX
from ..world import ADS, INTERESTS, Context
from .estimators import diagnostics, score

K = len(ADS)
SEGMENTS = [Context(*args) for args in product(INTERESTS, ("android", "ios"), (0, 18))]
SEGMENT = {(c.interest, c.device, c.hour >= 18): j for j, c in enumerate(SEGMENTS)}
LOGGERS = {"Uniform": np.full(K, 1/K), "Skewed": np.eye(K)[0] * .9 + .1/K}
TS_DRAWS = 2048


def segment(context):
    return SEGMENT[context.interest, context.device, context.hour >= 18]


@dataclass
class Frozen:
    table: np.ndarray

    def distribution(self, context, ads):
        return self.table[segment(context)]

    def observe(self, feedback):
        pass


def join_feedback(run):
    """Feedback can arrive out of order. Never impute pending installs."""
    events = {f.impression.request_id: f for f in run.feedback}
    ids = {i.request_id for i in run.impressions}
    if (len(ids) != len(run.impressions) or len(events) != len(run.feedback)
            or ids != events.keys() or run.daily[-1].pending):
        raise ValueError("Expected one mature label per request")
    return [events[i.request_id] for i in run.impressions]


def fit_snapshots(train, rng):
    labels = join_feedback(train)
    ucb, ts = LinUCB(), ContextualTS()
    for event in train.feedback:
        ucb.observe(event)
        ts.observe(event)

    # Install per impression = click probability times conversion given click.
    # Pool click frequencies across categories with the same match pattern.
    g = np.array([group(i.context, i.ad) for i in train.impressions])
    evening = np.array([i.context.hour >= 18 for i in train.impressions])
    cell = g % 4 + 4 * evening
    clicks = np.array([i.clicked for i in train.impressions])
    wins = np.array([f.installed for f in labels])
    theta = logistic(counts(g[clicks]), counts(g, wins))
    cvr = sigmoid(DESIGN @ theta)
    ctr = ((np.bincount(cell[clicks], minlength=8) + .5)
           / (np.bincount(cell, minlength=8) + 1))

    predictions, lin, thompson = [], [], []
    for c in SEGMENTS:
        groups = np.array([group(c, ad.name) for ad in ADS])
        predictions.append(ctr[groups % 4 + 4 * (c.hour >= 18)] * cvr[groups])
        lin.append(ucb.distribution(c, ADS))
        # This empirical table defines the target in both OPE and on-policy runs.
        choices = [ts.sample(c, ADS, rng) for _ in range(TS_DRAWS)]
        thompson.append(np.bincount(choices, minlength=K) / TS_DRAWS)
    return {"LinUCB": np.asarray(lin), "ContextualTS": np.asarray(thompson),
            "Random": np.tile(LOGGERS["Uniform"], (len(SEGMENTS), 1))}, np.array(predictions)


def example(run, events, pi, predictions, result):
    for j, i in enumerate(run.impressions[:100]):
        a = INDEX[i.ad]
        yield dict(request_id=i.request_id, day=i.day, interest=i.context.interest,
                   device=i.context.device, hour=i.context.hour, ad=i.ad, logged=i.propensity,
                   clicked=int(i.clicked), observed_day=events[j].observed_day,
                   installed=events[j].installed, target=pi[j, a], weight=result.weight[j],
                   prediction=predictions[j, a], dm=result.dm[j], dr=result.dr[j])


def experiment(task):
    seed, train_days, days, per_day = task
    train = simulate(UniformRandom(), days=train_days, per_day=per_day, seed=3*seed)
    targets, q = fit_snapshots(train, np.random.default_rng(3*seed + 1))
    settings = dict(days=days, per_day=per_day, seed=3*seed + 2)
    rows, sample = [], []
    reference = {}
    for logger, mu in LOGGERS.items():
        run = simulate(Frozen(np.tile(mu, (len(SEGMENTS), 1))), **settings)
        events = join_feedback(run)
        actions = [INDEX[i.ad] for i in run.impressions]
        y = [f.installed for f in events]
        p = [i.propensity for i in run.impressions]
        contexts = [i.context for i in run.impressions]
        idx = [segment(c) for c in contexts]
        predictions = q[idx]
        for name, table in targets.items():
            pi = table[idx]
            result = score(actions, y, p, np.broadcast_to(mu, pi.shape), pi, predictions)
            if name not in reference:
                # The hidden world enters only here, after estimation.
                exact = (pi * np.array([rates(c) for c in contexts])).sum(axis=1).mean()
                online = simulate(Frozen(table), **settings)
                if contexts != [i.context for i in online.impressions]:
                    raise RuntimeError("Mismatched test traffic")
                realized = np.mean([f.installed for f in join_feedback(online)])
                reference[name] = (1000*exact, 1000*realized)
            truth, replay = reference[name]
            rows.append(dict(seed=seed, logger=logger, policy=name, n=len(y),
                             expected_ipm=truth, realized_ipm=replay,
                             **diagnostics(result.weight),
                             **{k: 1000*v if v is not None else None
                                for k, v in result.estimates().items()}))
            if seed == 0 and logger == "Uniform" and name == "LinUCB":
                sample = list(example(run, events, pi, predictions, result))
    return rows, sample
