# Adaptive Ad Recommendation under Delayed and Partial Feedback

[راهنمای فاز اول](PHASE1.fa.md) · [آموزش فاز دوم](PHASE2.fa.md) · [راهنمای فاز سوم](PHASE3.fa.md)

## Phase 3 · Learning while conversions are still pending

[Open the offline Persian report locally](reports/phase3/compare-fa.html) to follow
clicks 18 and 981, inspect calibration, compare learning curves, and explore risk sets.
The benchmark has two parts. Five estimators predict seven-day conversion for
the same held-out clicks on a random-policy log. Separately, each method revises
daily ridge statistics for Contextual TS and LinUCB on fresh online trajectories.

| Method | Next-click log loss ↓ | Contextual TS IPM ↑ | LinUCB IPM ↑ |
|---|---:|---:|---:|
| Phase 2, wait for each final label | — | 26.264 | 26.050 |
| Provisional zero | 0.42742 | 25.750 | 25.825 |
| Mature cohorts only | 0.42580 | 18.946 | 16.779 |
| Inverse delay CDF | 0.42749 | 27.050 | 26.914 |
| Stratified Kaplan–Meier | 0.45177 | 26.332 | 26.421 |
| Joint logistic incidence and delay PMF | 0.42545 | 27.075 | 26.925 |
| Same-day control | — | 27.768 | 27.329 |

Across 20 paired seeds the joint model gained 0.811 installs per thousand
impressions over the phase-two Contextual TS baseline (95% paired bootstrap
interval 0.207 to 1.296). Its difference from weighting was 0.025 (−0.182 to
0.204). These are exploratory simulations with unadjusted intervals.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m adlab --policy ContextualTS --delay-model joint --seed 42
python -m adlab.delay.benchmark --workers 4 --seeds 20 --days 14 --per-day 1000 --test-days 7
python -m adlab.delay.report output/phase3
```

The benchmark writes CSV tables, configuration and a standalone HTML file in
`output/phase3`. The last command only refreshes the report. The bundled
[per-run results](reports/phase3/runs.csv), [prediction scores](reports/phase3/predictions.csv)
and [paired contrasts](reports/phase3/paired.csv) use the default dimensions.
For a single delayed run choose `naive`, `mature`, `weighted`, `survival` or
`joint` with either contextual policy. Omit `--delay-model` for phase-two behavior.

## Phase 2 · How much does delayed feedback cost?

Six learners, a random baseline and an oracle compete for one ad slot.
Each request has a single observed outcome. All numbers below come from
a synthetic environment with explicit category and device match features.

| Policy | Immediate IPM | End-of-day IPM | Delayed IPM | Delayed expected regret |
|---|---:|---:|---:|---:|
| Random | 8.65 | 8.65 | 8.65 | 289.67 |
| Greedy | 10.05 | 10.09 | 10.21 | 273.31 |
| ε-Greedy (0.10) | 10.09 | 10.22 | 10.09 | 273.27 |
| UCB1 | 8.84 | 8.83 | 8.70 | 287.63 |
| Beta Thompson | 10.10 | 9.65 | 9.74 | 274.06 |
| LinUCB | 28.19 | 27.33 | 26.05 | 46.48 |
| Contextual TS | 28.39 | 27.77 | 26.26 | 42.06 |
| Oracle | 29.37 | 29.37 | 29.37 | 0.00 |

IPM is final installs per 1,000 impressions. Contextual TS lost 1.50 IPM
under delayed reporting relative to the daily batch control. Its delayed
advantage over LinUCB was 0.21 IPM (paired 95% bootstrap interval −0.49
to 0.85). These results describe the simulator only.

### Reproduce with Python 3.10+ and NumPy

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m adlab --policy ContextualTS --mode delayed --seed 42
python -m adlab.evaluation.benchmark --workers 4 --seeds 20 --days 14 --per-day 1000
python -m adlab.evaluation.plots output/phase2
```

Open [the bundled Persian comparison](reports/phase2/compare-fa.html)
locally after downloading the repository, or open the regenerated
`output/phase2/compare-fa.html`. No server or network connection is needed.
Use `--workers 1` for serial runs. See `python -m adlab --help` for all choices.

- [Independent runs](reports/phase2/runs.csv) cover 20 paired seeds (0–19),
  12 policy configurations including five epsilon values, and three schedules.
- [Summary](reports/phase2/summary.csv) reports means, sample SDs and percentile
  intervals from 10,000 seed resamples. [Contrasts](reports/phase2/paired.csv)
  resample within-seed differences. These exploratory intervals are unadjusted.
- [Learning curves](reports/phase2/curves.csv) credit all installs to the day
  of the impression after complete follow-up. Pending labels never train a policy.
- [Configuration](reports/phase2/config.json) records the exact runtime versions.
  The original zero-one feature experiment is archived under
  [encoding-check](reports/encoding-check) for the LinUCB cold-start comparison.

The simulator uses a fixed six-ad catalog. Both contextual learners share a
linear model across ads. Gaussian Thompson sampling approximates binary rewards.
The two Thompson methods sample actions directly and leave marginal propensity
blank in the logs. Do not feed those missing propensities to an IPS estimator.

## Phase 1 · Simulator and random baseline

Phase 1 simulates six ads, one placement per independent request and a
uniform random baseline. From this directory, use Python 3.10+ and NumPy.

```sh
python -m pip install -r requirements.txt
python -m adlab --days 14 --per-day 1000 --seed 42
python -m unittest discover -s tests -v
```

Open `output/replay-fa.html` offline to follow example requests. The CSVs
separate impressions from labels. When reconstructing a training snapshot,
filter feedback by observed_day before joining by request_id. Clicks are
known after the decision. Reusing an output path replaces generated reports.
This prototype keeps events in memory. All rates and delays are synthetic.

## Earlier two-segment experiment (standalone simulate.py)

Install NumPy and run `python simulate.py`. Each of 20 seeds supplies identical
traffic and uniform outcome draws across policies. Each day 2,000 impressions
are split across two segments. A learner sees only the chosen ad's label.
Segment-specific Thompson sampling uses Beta(1,99) priors for three ads.
Synthetic installs are reported after 5, 1 and 7 days respectively.

| Policy | Final installs per 1,000 ± run SD | Expected missed installs over 60 days |
|---|---:|---:|
| Uniform random | 9.98 ± 0.23 | 720.23 |
| Freeze labels after one day | 9.97 ± 0.28 | 720.02 |
| Freeze labels after seven days | 15.05 ± 0.27 | 106.45 |

Final scoring includes late arrivals even for the last day. Regret sums the
gap between the best segment probability and the chosen ad's probability.
The one-day policy permanently misses all positives for two arms. This is
a deliberately severe scenario. Vary LAGS and RATES to test sensitivity.
No company data or production lift is represented here.
