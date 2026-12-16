"""One simulation engine with immediate, same-day batch or delayed feedback."""
from collections import defaultdict
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from .world import ADS, WINDOW, Ad, Context, outcome, traffic


@dataclass(frozen=True)
class Impression:
    request_id: int
    day: int
    context: Context
    ad: str
    propensity: float | None
    clicked: bool
    off_greedy: bool | None = None


@dataclass(frozen=True)
class Feedback:
    impression: Impression
    observed_day: int
    installed: int


@dataclass(frozen=True)
class Daily:
    day: int
    impressions: int
    clicks: int
    installs_received: int
    negatives_received: int
    pending: int


@dataclass
class Run:
    impressions: list[Impression]
    feedback: list[Feedback]
    daily: list[Daily]


class DistributionPolicy(Protocol):
    def distribution(self, context: Context, ads: tuple[Ad, ...]) -> list[float]:
        """Probability of selecting each ad given what is known now."""
        ...

    def observe(self, feedback: Feedback) -> None: ...


class SamplingPolicy(Protocol):
    def sample(self, context: Context, ads: tuple[Ad, ...], rng: np.random.Generator) -> int: ...

    def observe(self, feedback: Feedback) -> None: ...


Policy = DistributionPolicy | SamplingPolicy
MODES = ("immediate", "same_day", "delayed")


class UniformRandom:
    def distribution(self, context, ads):
        return [1 / len(ads)] * len(ads)

    def observe(self, feedback):
        pass  # The baseline never learns.


def simulate(policy: Policy, *, days=14, per_day=1000, seed=42, mode="delayed") -> Run:
    if mode not in MODES:
        raise ValueError(f"Unknown feedback mode: {mode}")
    if days < 1 or per_day < 1:
        raise ValueError("days and per_day must be positive")
    world_seed, choice_seed = np.random.SeedSequence(seed).spawn(2)
    world_rng = np.random.default_rng(world_seed)
    choice_rng = np.random.default_rng(choice_seed)
    queue = defaultdict(list)
    run = Run([], [], [])
    sample = getattr(policy, "sample", None)
    diagnostic = getattr(policy, "off_greedy", None)
    observe_day = getattr(policy, "observe_day", None)
    if observe_day is not None and mode != "delayed":
        raise ValueError("Daily delay models require the delayed schedule")

    # 1. Generate requests only during the serving period.
    # 2. Continue processing feedback after serving stops.
    tail = WINDOW if mode == "delayed" else 0
    for day in range(1, days + tail + 1):
        n = per_day if day <= days else 0
        clicks = 0
        for context, draw in traffic(world_rng, n):
            if sample is None:
                weights = policy.distribution(context, ADS)
                index = int(choice_rng.choice(len(ADS), p=weights))
                propensity = float(weights[index])
            else:
                index = sample(context, ADS, choice_rng)
                propensity = None  # The winning draw is not a marginal probability.
            off_greedy = diagnostic(index) if diagnostic else None
            ad = ADS[index]
            clicked, reward, delay = outcome(context, ad, draw)
            impression = Impression(len(run.impressions) + 1, day, context,
                                    ad.name, propensity, clicked, off_greedy)
            run.impressions.append(impression)
            clicks += int(clicked)
            due = day + delay if mode == "delayed" else day
            event = Feedback(impression, due, reward)
            queue[due].append(event)
            if mode == "immediate":
                policy.observe(event)

        # A policy sees exactly one final label per shown ad, only when due.
        arrived = queue.pop(day, [])
        if observe_day is not None:
            # The daily learner sees clicks and due labels only, never the queue.
            today = run.impressions[-n:] if n else []
            observe_day(day, today, arrived)
        elif mode != "immediate":
            for event in arrived:
                policy.observe(event)
        run.feedback.extend(arrived)
        positives = sum(event.installed for event in arrived)
        run.daily.append(Daily(day, n, clicks, positives, len(arrived) - positives,
                               len(run.impressions) - len(run.feedback)))
    return run
