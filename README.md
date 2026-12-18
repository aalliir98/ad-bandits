# Adaptive Ad Recommendation under Delayed and Partial Feedback

AdLab simulates ad selection when only the displayed ad receives feedback
and installs can arrive up to seven days later. It compares bandit policies,
models delayed conversions, evaluates frozen policies on historical logs and
runs randomized online experiments in a synthetic world.

[دموی مصاحبه و راهنمای فارسی](PHASE6.fa.md) · [گزارش نهایی آزمایش‌ها](reports/phase6/RESULTS.fa.md) · [Architecture](ARCHITECTURE.md)

## Phase 6 · Interactive dashboard

**Quick demo** — Open [dashboard-fa.html](reports/phase6/dashboard-fa.html)
locally in a browser. The portable edition includes five precomputed scenarios
and eight policy choices. Download the repository to keep links to the earlier
standalone reports working.

**Fresh simulations** — From the repository root, use Python 3.10+ and NumPy.

```sh
python -m pip install -r requirements.txt
python -m adlab.dashboard --open
```

The [local dashboard](http://127.0.0.1:8765/) runs on this computer.
Use `--port 8877` to change the port and Ctrl+C to stop the server.
Select policies and adjust traffic, feedback schedule, delay model, seed
and exploration parameters. Compare cumulative installs, IPM, click rate,
regret and optimal choices. Move the day slider to inspect unresolved clicks.
The other tabs explore saved multi-run results. Export the current main
table as CSV. All install experiments use simulated traffic.

![AdLab Persian dashboard with a learning curve, exposure shares and policy comparison](reports/phase6/preview.png)

The default dashboard shows one seed. For conclusions use the
[multi-run analysis](reports/phase6/RESULTS.fa.md). The joint delay model
gained 0.811 installs per thousand in the matched simulation, while the
randomized split-traffic comparison was inconclusive. The two designs give
each learner different amounts of data.

```sh
python -m adlab.dashboard --build
python -m unittest discover -s tests
```

The build command refreshes the portable demo from the simulator and saved
tables. No separate frontend installation is required.

### Persian guides

[۱ · شبیه‌ساز](PHASE1.fa.md) · [۲ · انتخاب تبلیغ](PHASE2.fa.md) · [۳ · تأخیر نصب](PHASE3.fa.md) · [۴ · ارزیابی آفلاین](PHASE4.fa.md) · [۵ · آزمایش آنلاین](PHASE5.fa.md) · [۶ · داشبورد](PHASE6.fa.md)

## Phase 5 · Randomized online evaluation in the simulator

[Open the standalone Persian report locally](reports/phase5/compare-fa.html)
to switch between A/B and A/A, move the observation day and inspect late installs.
Each synthetic request represents one independent user with one impression.
Each day we randomly assign exactly 500 of 1,000 requests to each arm before
observing outcomes. Both policies learn nightly using their own histories and
random streams. A uses Contextual TS with resolved labels. B uses Contextual TS
with phase three's joint delay model. All requests stay in their assigned arm.

| Metric across 40 trials | A | B | B − A | 95% interval for difference |
|---|---:|---:|---:|---:|
| Final installs per 1,000 impressions | 25.961 | 26.229 | +0.268 | −0.686 to +1.189 |
| Known IPM when serving stopped | 21.314 | 21.696 | +0.382 | −0.600 to +1.321 |
| CTR (%) | 10.632 | 10.913 | +0.281 pp | +0.069 to +0.501 pp |

The primary outcome is final IPM after 14 days of serving and seven days
of follow-up. The two-sided paired swap test gave p = 0.58105. The observed
1.03% relative increase is inconclusive. CTR and stop-day IPM are descriptive.
Because learning links outcomes within an arm, we bootstrap whole trial
pairs 10,000 times and swap whole arm histories under the exchangeability
null (19,999 Monte Carlo swaps with a plus-one correction, exact up to 14 pairs).
These results concern repeated synthetic trials at this traffic level.

**A/A warning.** The original matched control comparison used the same algorithm
in both arms and still gave −1.514 IPM (p = 0.00680). We kept this result and
ran a [separate follow-up](reports/phase5/aa_check.csv) on seeds 40–439.
The pooled difference was +0.349 IPM (p = 0.06335). Two of ten new batches
crossed 0.05. These exploratory checks do not establish calibration. Tests
verify exact daily balance, feedback isolation, mirrored assignments and
reproducibility. The original A/B and A/A share traffic and the A trajectory.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m adlab.ab.benchmark --workers 4
python -m adlab.ab.check output/phase5 --workers 4
python -m adlab.ab.report output/phase5
```

The first benchmark writes [runs](reports/phase5/runs.csv),
[daily means](reports/phase5/daily.csv), [contrasts](reports/phase5/summary.csv),
[settings](reports/phase5/config.json) and HTML to `output/phase5`.
The optional check adds ten independent A/A batches and refreshes the report.
The final command only rebuilds HTML. Use `--control LinUCB --variant LinUCB-joint`
for a different comparison. Use separate output folders for different designs.

The planning calculator takes `--baseline 0.025 --lift 0.05` as a fixed-rate
example. Detecting a change from 2.5% to 2.625% needs approximately 250,846
independent observations per arm by a two-proportion normal approximation
with 80% power and two-sided 5% significance. Adaptive policies change over
time, so this is a planning reference only.

## Phase 4 · Off-policy evaluation

[Open the standalone Persian report locally](reports/phase4/compare-fa.html)
to switch logging policies, compare estimates with simulator ground truth and
trace a single impression through the calculation.

Each of 20 seeds trains LinUCB, Contextual TS and a click × conversion reward
model on three days of uniform traffic followed through the seven-day window.
The evaluation freezes the policies and uses 14,000 fresh requests per seed.
Contextual TS uses a fixed empirical distribution from 2,048 draws per segment.
Both logging policies, the direct simulator run and the exact expected value
share the same test traffic. We evaluate fixed decisions, without subsequent
online updates. The random target is a control.

| Target | Logger | Mean effective sample size | IPS RMSE | SNIPS RMSE | DM RMSE | DR RMSE |
|---|---|---:|---:|---:|---:|---:|
| LinUCB | Uniform | 2,329 | 3.897 | 4.157 | 5.438 | 4.130 |
| LinUCB | 91.7% ad A | 321 | 13.562 | 12.789 | 5.438 | 13.011 |
| Contextual TS | Uniform | 2,526 | 3.733 | 3.940 | 5.151 | 3.934 |
| Contextual TS | 91.7% ad A | 347 | 13.085 | 12.343 | 5.151 | 12.549 |

Errors are in installs per thousand impressions relative to the conditional
expected value. The [summary](reports/phase4/summary.csv) includes bias,
MAE, RMSE and paired differences in absolute error versus IPS with exploratory
95% bootstrap intervals over seeds. DM uses the same fitted model and contexts
for both loggers, so its predictions stay fixed. Its accuracy depends on model fit.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m adlab.ope.benchmark --workers 4 --download
python -m adlab.ope.report output/phase4
```

Omit `--download` for a simulation-only run. Use `--data output/phase4-data`
to reuse the three verified files offline. The last command refreshes the HTML
from saved tables. Input URLs and SHA-256 digests are recorded in
[config.json](reports/phase4/config.json). Only derived click summaries and
synthetic logs are included here.

The [click analysis](reports/phase4/clicks.csv) has two separate examples.

- [ZOZO Open Bandit Dataset](https://github.com/st-tech/zr-obp/tree/master/obd),
  [Saito, Aihara, Matsutani and Narita](https://arxiv.org/abs/2008.07146).
  Fit smoothed item frequencies and click rates by position on Nov 24–26, 2019
  from the BTS sample. Evaluate that fixed exposure mix and a uniform control
  on 6,023 random-policy rows from Nov 27–30. Assume no cross-position effects.
  The estimand is marginal CTR by slot. Day bootstrap intervals condition on
  the fitted model and target. Four days and 25 clicks limit interpretation.
- [Criteo banner sample, Lefortier et al.](https://www.cs.cornell.edu/~adith/Criteo/).
  For uniform ordered slates without replacement, correct for 10% retention
  of non-clicks. Only chosen-slate propensities are used. Support cannot be
  verified for every possible slate. Effective sample size is about 14 out of
  412, so IPS and SNIPS are diagnostic only.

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
