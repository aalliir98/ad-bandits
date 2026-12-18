# How AdLab works

The code follows one ad decision from request to final label. The simulator,
analysis jobs and browser interface share the same Python policy implementations.

```mermaid
flowchart TD
    W[World and synthetic traffic] --> S[Simulation engine]
    S -->|Context and candidate ads| P[Selection policy]
    P -->|Chosen ad| S
    S --> Q[Feedback queue]
    Q -->|Released labels only| P
    Q --> H[Daily click history]
    H --> D[Delay models]
    D --> P
    S --> R[Impressions, feedback, daily counts]
    R --> E[Evaluation after follow-up]
    E --> L[Live dashboard comparison]
    E --> B[Benchmark tables]
    O[Public click samples] --> OPE[Offline evaluation]
    R --> OPE
    OPE --> B
    B --> V[Saved results and portable demo]
```

## Boundaries and invariants

| Module | Responsibility |
|---|---|
| [world](adlab/world.py) | Six ads, independent contexts, private random draws, click and conversion probabilities, and delay distribution. |
| [experiment](adlab/experiment.py) | Select one action, append an impression, schedule one label, and release it on the observation day. A delayed run drains the queue for seven days after serving. |
| [policies](adlab/policies) and [features](adlab/features.py) | Select using information available at decision time. Contextual models share features across actions. Sampling policies can choose directly without logging a marginal action probability. |
| [delay](adlab/delay) | Maintain as-of snapshots of clicked impressions. Replace provisional credit during nightly updates to avoid double counting. |
| [metrics](adlab/metrics.py) and [evaluation](adlab/evaluation) | Use simulator probabilities for the oracle and regret. Compute final rates after joining mature labels to impressions by request ID. |
| [ope](adlab/ope) | Fit policies and predictions on earlier data, freeze the target, check support, then evaluate on fresh logs. Keep public clicks separate from simulated installs. |
| [ab](adlab/ab) | Split daily traffic before observing outcomes. Route delayed feedback to the original arm. Resample complete trial pairs for uncertainty. |
| [dashboard](adlab/dashboard) | Validate settings, construct fresh policies, run comparisons, read benchmark tables and render the Persian interface. |

Changing the policy does not change traffic for fixed simulation dimensions
and seed. This allows paired comparison across full runs. In the randomized
A/B experiment each arm receives a disjoint half of the same day's traffic.
In the OPE experiment the target remains fixed during evaluation.

## Dashboard data paths

1. **Live simulation.** `python -m adlab.dashboard` binds to the loopback
   interface. The initial page includes a default comparison. Submitting the
   form posts a JSON object to `/api/simulate`. Each policy gets a new learner,
   an identical world seed and an independent run object. Results stay in
   memory. The server accepts one simulation at a time and serves only the
   dashboard and four allowlisted reports.
2. **Saved experiments.** At startup the adapter reads versioned CSV tables
   and JSON settings under `reports/phase2` through `reports/phase5`.
   Filters change the displayed subset. Live settings do not rewrite these
   tables. Regenerate the relevant benchmark and restart to load new tables.
   The final narrative describes the bundled experiments.
3. **Portable demo.** `python -m adlab.dashboard --build` evaluates all eight
   choices in five scenarios and inlines those results, the saved tables, CSS
   and JavaScript into `reports/phase6/dashboard-fa.html`. It needs no network,
   external fonts or package manager. Keep sibling report folders for the
   optional full-report links. Rebuild after changing source files or results.

### Local comparison contract

```json
{
  "days": 14,
  "per_day": 1000,
  "seed": 42,
  "mode": "delayed",
  "correction": "wait",
  "policies": ["ContextualTS", "LinUCB", "Thompson", "Random"],
  "epsilon": 0.1,
  "alpha": 0.2,
  "scale": 0.1
}
```

A successful response contains the submitted configuration and one entry per
policy. Each entry has a `final` summary, a `curve` of cumulative final outcomes
by impression day, and a `history` of known and pending labels by observation
day. The curve includes outcomes learned after serving stopped. History is
strictly as of each day. The browser exports the selected analysis as CSV.

Input bounds are defined once in [data.py](adlab/dashboard/data.py).
A simulation can request up to 180,000 total impressions across policies.
The cap keeps this demo responsive. The benchmark CLIs support larger jobs.
The service is intended for a local development machine. It has no user
accounts, durable job storage or remote hosting configuration.

## Verification

Run `python -m unittest discover -s tests`. The dashboard tests compare results
with the underlying simulator, check delayed attribution, verify that changing
policy order preserves results, exercise HTTP validation and compare the bundled
archive with its source tables. For a manual end-to-end check use the
[three-minute walkthrough](PHASE6.fa.md).
