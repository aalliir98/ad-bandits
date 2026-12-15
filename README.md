# Adaptive Ad Recommendation under Delayed and Partial Feedback

[راهنمای فارسی فاز اول و مثال قدم‌به‌قدم](PHASE1.fa.md)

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
