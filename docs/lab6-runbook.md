# NorthStar — Lab 6: Monitoring, Alerts, SLOs, and Runbooks

This is the written record for Lab 6 (monitoring & reliability). It contains
**Task 2** (drift detection plan), **Task 4** (SLO design), and **Task 5**
(runbooks). Task 3's alert architecture lives in `monitoring/alerts/` (see that
directory's README and the Terraform), and the live evidence is in
`docs/lab6-monitoring-output.txt`.

The live run this is based on (2026-11-28): endpoint `northstar-churn-prod`
deployed at 90/10 (champion/canary) on `ml.t2.medium` with data capture at
100%, model package v9. The drift job analysed the **champion** variant.

---

## Task 2 — Drift detection plan (15 points)

### 2.1 Drift types most likely for this domain

NorthStar's churn model is trained on purchase history — recency, tenure,
frequency, spend, basket, category diversity, online/store ratio. The
predictors are *behavioural* counters, so they drift whenever the customer
behaviour they measure changes. For a retail churn model the realistic
drivers are:

1. **Seasonal promotions (the leading candidate).** Promotions change purchase
   frequency and order value in a burst, then the model sees a spike or a
   trough in `purchase_frequency_30d` and `avg_order_value` right after the
   promo. This is pure **data (distribution) drift** — the relationship between
   behaviour and churn is the same, but the input distribution moves. This is
   exactly what PSI on these features is for.
2. **Catalog / assortment changes.** Adding or removing product categories
   shifts `category_diversity_score` and `avg_order_value`. A new category mix
   changes the feature distribution even if the churn relationship is stable —
   again data drift.
3. **Economic shifts.** A downturn changes average spend and purchase frequency
   across the whole population at once; all frequency/spend features drift
   together. This is the slow, broad "macro" mode of drift.
4. **Concept drift (the slow one).** The churn label is only observable after
   the 90-day holdout has elapsed, and the *meaning* of "churn" can drift as
   NorthStar's retention strategy changes (e.g. a win-back campaign makes
   previously-churned customers come back). Here the inputs can stay stable
   while the input→churn mapping changes. Input-drift tests cannot see this —
   it needs a proxy signal (below).

Data drift on the recency/frequency features is the leading candidate for an
alert in this model; concept drift is the slow one that requires the proxy.

### 2.2 Statistical tests chosen (per feature)

The per-feature plan is the `DRIFT_PLAN` dict in `monitoring/evidently_drift.py`.
The **baseline window** is the full reference distribution
(`monitoring/baseline/baseline.csv`, 9,999 rows across all 11 features). The
**comparison window** is the captured inference traffic for the champion
variant (the same 11 features, one row per invocation).

| Feature | Test | Threshold | Rationale |
| --- | --- | --- | --- |
| `days_since_last_purchase` | PSI | 0.2 | Recency is the strongest churn predictor; a shift here (people stop buying) is the clearest early churn drift. PSI is a distribution-distance statistic, so a shift of any shape is caught. |
| `purchase_frequency_30d` | PSI | 0.2 | The short-horizon frequency is the most responsive to promotion/campaign changes; PSI 0.2 is the standard "notable drift" cutoff. |
| `avg_order_value` | PSI | 0.2 | Order value shifts with promotions, mix changes, and macro shifts; PSI 0.2 catches a meaningful distributional change. |
| `category_diversity_score` | KS | 0.05 | A continuous, roughly unimodal score. The KS test compares CDFs and flags a shift in central tendency; the 0.05 p-value keeps it conservative so it only fires on a real distributional difference. |
| `total_spend_90d` | KS | 0.05 | The 90-day spend is right-skewed; KS on the CDF is robust to the skew, and the 0.05 p-value is the "5% of the time this difference happens by chance" gate. |

The other six features (`customer_tenure_days`, `purchase_frequency_90d`,
`purchase_frequency_180d`, `total_lifetime_value`, `avg_basket_size_6m`,
`online_to_store_ratio`) are deliberately **not** monitored: they are slow-moving
or redundant with the five above (tenure and lifetime value barely move
month-to-month; the 90d/180d frequencies are linear combinations of the 30d
frequency plus longer windows). Monitoring all eleven would raise the
false-alarm rate without adding signal. This is a deliberate choice: monitor
the five that change fast and predict churn, not the whole vector.

**Why PSI for the first three and KS for the last two.** PSI and KS both detect
distribution drift, but they behave differently. PSI is a symmetric,
magnitude-sensitive distance — a large value shift moves it a lot. KS is a
p-value — it reports the probability that two samples come from the same
distribution, so it is a statistical-significance gate. **They move in opposite
directions: PSI rises with drift, KS falls with drift.** This is why
`drift_direction()` in `evidently_drift.py` is a function rather than a single
comparison: a naive `value > threshold` loop inverts KS and reports *no drift*
on maximally drifted data (0.0 is not greater than 0.05), failing silently and
looking like a clean run. The plan must match the `DRIFT_PLAN` dict exactly, or
the job will not report the features you intended.

### 2.3 Concept drift detection

The churn label is only observable after the full 90-day holdout has elapsed,
so the ground truth for a prediction made today does not exist until three
months from now. That means **input (data) drift cannot catch concept drift** —
the model can start making systematically wrong predictions while the input
distribution stays identical (e.g. NorthStar launches a win-back program that
re-engages a cohort, so "no purchase in 90 days" no longer means the customer
is about to churn).

**Proxy signal: the model's score distribution over time.** The endpoint
captures every predicted churn probability (the model output). If the
predicted-score distribution shifts — the mean score climbs (more customers
predicted to churn) or the spread changes — that is evidence that either (a)
the customer population is changing in a way the model misreads, or (b) the
input→churn mapping has drifted (concept drift). Concretely:

- **Lag.** The ground truth for a prediction at time *t* is known at *t* + 90
  days, but the score distribution at *t* is known immediately. So the score
  shift is observable up to ~90 days *before* we can confirm it with labels.
  The usable lead time is 90 days minus how long we need the score distribution
  to be stable enough to measure (a few days), i.e. the proxy leads the
  ground-truth confirmation by ~85+ days. That is the whole point of a proxy:
  it is early, and it is imperfect.
- **Secondary proxy: early-return rate on the contacted cohort.** NorthStar
  contacts high-risk customers. If, after a campaign, the early-return rate on
  the contacted cohort rises, that suggests the model is over-predicting churn
  for that cohort (concept drift toward "these customers are sticky"). This
  is a ground-truth-adjacent signal with a shorter lag (weeks) but noisier
  (small cohort, campaign confounds).
- **How we would monitor it.** Compare the rolling distribution of the captured
  predicted scores against the baseline score distribution (the distribution of
  predictions the reference model made on the baseline features). A sustained
  shift in the mean score (e.g. > 5 percentage points over a rolling 7-day
  window) is a concept-drift candidate. Because the score is a single float per
  captured row (the endpoint output), this is cheap to compute in the drift job.

**Caveat.** The score distribution shifts when *either* data drift *or*
concept drift occurs, so the score proxy cannot by itself distinguish the two.
It is a net signal: it tells you "something about the model's inputs or its
mapping has moved" and triggers a human to decide whether it is a data issue
(retrain with fresher features) or a concept issue (the definition of churn
changed). That is the correct use of a proxy — flag, don't auto-act.

---

## Task 4 — SLO design (15 points)

An SLO is a monthly promise expressed as a target; an **error budget** is the
amount of that promise you are allowed to consume before the SLO is considered
breached. The error budget is what governs deployment freezes: when you are
close to spending the whole budget, you pause risky changes. The alert
threshold (e.g. 200 ms) is deliberately *looser* than the SLO target (e.g.
20 ms) — the SLO is the promise you make, the alert is the point at which you
wake a human.

The traffic scale assumed for these budgets: the endpoint serves a steady state
of **~50,000 predictions/month** (~1,666/day), a reasonable mid-size retail
inference volume. A month is 730 hours (43,800 minutes).

### The four SLOs

| SLO | Target | SLI | Error budget | Deployment freeze trigger |
| --- | --- | --- | --- | --- |
| **Availability** | 99.5% | successful predictions / total requests | **250 failed predictions/month** (0.5% of 50,000) | Freeze deploys while >50% (125 failed predictions) of the availability budget is consumed in the trailing 7 days. |
| **Latency (p95)** | < 20 ms (`ModelLatency` ≤ 20000 µs) | requests completing < 20 ms / total requests | **2,500 requests/month** may exceed 20 ms (5% of 50,000 — the p95 tail) | Freeze deploys while p95 > 20 ms for more than 5 minutes in the trailing 7 days. |
| **Prediction quality** | Recall@10% ≥ 0.25 on weekly sample | weekly samples passing threshold / total weekly samples | **1 of ~4 weekly samples/month** may fall below the 0.25 recall threshold | Freeze deploys when 2 consecutive weekly samples fall below the 0.25 threshold. |
| **Fairness** | recall gap across loyalty tiers ≤ 10 pp | weeks within threshold / total weeks | **1 of ~4 weekly samples/month** may exceed the 10 pp recall gap | Freeze deploys when 2 consecutive weekly samples exceed the 10 pp gap. |

### Why the latency SLO is 20 ms while the alert fires at 200 ms

An SLO is a monthly promise spent as an error budget; the alert is the point at
which you wake a human. Steady-state p95 on this endpoint is **~4.15 ms**, so a
200 ms SLO is unbreachable and teaches nothing — it would never fire and the
error budget would never be consumed. At **20 ms** there is roughly 5× margin
over the steady-state p95, so the SLO is meaningful but not trivially breached
by noise.

The intended lesson: **every deploy's cold start (~24,000 µs = 24 ms) breaches
the 20 ms latency SLO.** So each deployment consumes a chunk of the monthly
latency error budget. That is exactly why error budgets govern deployment
freezes — you don't want to ship many deploys/month when each one eats a chunk
of the p95 budget, because the budget would be exhausted before the month ends
and you'd have no margin for a real incident.

### Why the quality threshold is 0.25, not a rounder number

~22% positives in the population caps top-10% recall near 0.45; the Lab 3
reference model achieved **0.3106**; Lab 4's promotion gate is **≥ 0.25**. An
SLO above the shipping gate is a broken alarm you will learn to ignore — it
would never fire, or it would fire so rarely that the error budget is
meaningless. Setting it at the shipping gate (0.25) means the SLO is the floor
you ship at, and any degradation below it is a real regression to freeze on.

### Fairness note

The fairness SLO measures the recall gap across loyalty tiers (the difference
in recall between the highest and lowest loyalty tiers). A 10 pp gap means the
model is up to 10 percentage points less likely to recall (flag for outreach)
a customer in one tier than another. This is the threshold for a "fair enough"
deployment; the gap is measured on the same weekly sample as the quality SLO,
so the two share the ~4-weeks-per-month cadence and the same freeze logic.

---

## Task 5 — Runbooks (20 points)

Two runbooks, both grounded in this run's live evidence (the drift job and the
`ModelLatency` metrics). Each has the six required sections: Detection, Triage,
Containment Options, Escalation, Resolution Verification, Post-Incident Actions.

This run's observed reference numbers (from the live endpoint and the drift job):
steady-state `ModelLatency` p95 ≈ **4,380–4,735 µs** (t2.medium, the two stable
hours after the deploy burst), p99 ≈ **7,500–8,550 µs**; the first hour after
`InService` was the cold start, p95 ≈ **8,315 µs** / p99 ≈ **25,523 µs**
(slowest single call ≈ 25.5 ms, ~3× steady-state p99). All of these are far
below the 200,000 µs rollback threshold and the 500,000 µs critical threshold.
Drift job `nsc-evidently-1795896397` reported `drift_detected=false`,
`violation_count=0`, `baseline_records=9999`, `captured_records=589`, with all
five features inside threshold: `days_since_last_purchase` PSI 0.0083,
`purchase_frequency_30d` PSI 0.0150, `avg_order_value` PSI 0.0200 (all < 0.2);
`category_diversity_score` KS 0.9999, `total_spend_90d` KS 0.8629 (all > 0.05).
The capture was generated from the same feature set as the baseline, so no drift
is expected.

Note: `ModelLatency` is published by the endpoint **only while it is receiving
inference traffic**. After the last traffic burst (~13:59 PDT) the endpoint sat
idle, so no new latency data was emitted and the three latency alarms report
`no datapoints were received` (state OK, not breaching, because of
`TreatMissingData: notBreaching`). The CPU/memory and custom-metric alarms
(`CPUUtilization`, `MemoryUtilization`, `EndpointUp`, `DriftDetected`,
`ChurnAlertVolume`) are evaluated on live data.

---

### Runbook A — Data drift detected (PSI > 0.2 on `days_since_last_purchase`)

**Detection**
- Primary alert: `northstar-model-drift` (P3). Metric `DriftDetected` in
  namespace `NorthStar/ChurnModel`, dimension `EndpointName=northstar-churn-prod`,
  threshold `>= 1`, 1 period (300 s). It fires when the drift job's
  `drift_violations.json` has `drift_detected = true` and `publish_metrics.py`
  published it as 1.
- Secondary confirming signals:
  1. Read the job's `drift_violations.json` from S3
     (`s3://northstar-dev-data-<acct>/monitoring/reports/<job>/drift_violations.json`)
     and note which feature(s) violated and their actual values (e.g.
     `days_since_last_purchase` PSI = 0.31 > 0.2).
  2. Inspect the `per_feature` block to see which features are close to
     threshold (a cluster near the threshold suggests a broad distributional
     shift, not a single-feature blip).
  3. Compare the captured input distribution against the baseline to confirm the
     shift is in the *inputs* (data drift) and not just the model output scores
     (which would point to concept drift — see Task 2.3).
  4. Cross-check `ChurnAlertVolume` against its 7-day average — a collapsing
     volume alongside input drift means the business impact is already visible.
- In this run the drift job reported `drift_detected=false`,
  `violation_count=0`, and all five features inside threshold (capture was
  generated from the same feature set as the baseline) — i.e. the clean case,
  which is the expected result, not a failure.

**Triage** (target < 5 min)
1. Confirm the alarm state and read `drift_violations.json` to identify the
   violating feature(s), the test (PSI/KS), and the value vs. threshold.
2. Decide data vs. concept drift: is the *input* distribution shifted (data
   drift) or did the input shift but the model's output scores shifted too (possible
   concept drift)? Use the captured inputs vs. baseline for the first.
3. Check for a known transient: seasonal promotion, catalog change, or the
   scheduled retraining window (P3 drift is suppressed 02:00–03:00 UTC Mon–Fri
   because the retrain legitimately shifts the score distribution).
4. Assess business impact: is `ChurnAlertVolume` collapsing (>30% below the
   7-day average)? If yes, the drift is already hurting the business.
5. Decide the path: keep serving (drift is minor / transient) or retrain.

**Containment Options**
- Option A — graceful degradation (no downtime): keep the current model serving
  but mark it degraded. Downstream consumers receive a confidence flag and the
  business team is alerted to treat predictions with caution; do not retrain yet.
  This is the fallback when drift is mild or clearly a known transient — the
  model keeps serving, nothing is taken down.
- Option B — retrain: trigger the Lab 4 CI/CD pipeline to retrain the churn model
  with the freshest features, validate (AUC, Recall@10% ≥ 0.25), and roll the new
  model out via canary. This is the full fix but takes hours; use it when drift is
  sustained and the model's predictions are materially off.

**Escalation**
- Trigger beyond on-call: drift on a core feature (`days_since_last_purchase` or
  `purchase_frequency_30d`) persisting for > 1 hour after containment, OR
  `ChurnAlertVolume` dropping > 30% below the 7-day average.
- Who is paged: the `northstar-ml-platform-oncall` role. If unresolved after the
  on-call's 30-minute response, page the `northstar-ml-platform-lead` role.
- Response SLA: on-call acknowledges within 30 minutes; if escalated, the platform
  lead responds within 30 minutes.

**Resolution Verification**
- The `northstar-model-drift` alarm returns to `OK` (`DriftDetected < 1` for one
  period).
- A fresh drift-job run reports `drift_detected=false`, `violation_count=0`, and
  every `per_feature` value within its threshold.
- `ChurnAlertVolume` is back within 30% of the 7-day average.

**Post-Incident Actions** (within 24 h)
- If the model was retrained: verify the new model's metrics (AUC, Recall@10%)
  meet or beat the baseline before it becomes champion.
- If the shift was a legitimate distributional change (e.g. seasonal), rebuild
  the drift baseline from the latest features so the next run compares like with
  like.
- If it was a one-off transient (a promotion), record it in the drift plan as a
  known transient with the date, so it isn't misread next time.
- Postmortem required: **yes** if the drift caused materially wrong predictions
  (`ChurnAlertVolume` collapsed > 50% or the model had to be rolled back); **no**
  if it was a minor transient that self-resolved with no business impact.

---

### Runbook B — Inference latency spike (p95 > 500 ms for > 5 min)

**Detection**
- Primary alert: `northstar-endpoint-latency-critical` (P1). Metric `ModelLatency`
  p95 (ExtendedStatistic) > `500000` µs, 5 × 60 s, on the endpoint. It fires only
  on a sustained, severe spike — not on a brief cold start.
- Secondary alert: `northstar-endpoint-latency` (P1) fires earlier, at p95 >
  `200000` µs for 3 × 60 s, giving a head-start before the critical alarm.
- Secondary confirming signals:
  1. Pull `ModelLatency` p50/p95/p99 over the trailing window
     (`aws cloudwatch get-metric-statistics --extended-statistics p50 p95 p99`)
     to see the shape: a single high first call after a deploy is a cold start;
     a sustained elevated p95 is a real problem.
  2. Check instance CPU and memory (`CPUUtilization`, `MemoryUtilization` in
     `/aws/sagemaker/Endpoints`) — saturation suggests an instance overload.
  3. Check the endpoint status (InService? any instance count changes?).
  4. Note whether it correlates with a deploy (cold start is ~6× steady state).
- In this run the steady-state p95 was ~4,380–4,735 µs and the first hour after
  deploy was ~8,315 µs p95 / ~25,523 µs p99 (cold start) — i.e. the latency SLO's
  20 ms target is breached by the cold start, but the P1 500 ms alarm was never
  tripped (the slowest call stayed ~5× below the 500 ms threshold). The three
  latency alarms read OK with "no datapoints" at capture time because the
  endpoint was idle (ModelLatency is only published during active traffic — see
  the note at the top of this task).

**Triage** (target < 5 min)
1. Confirm the alarm state (p95 > 500 ms for > 5 min) and read the latency trend
   to distinguish a cold start from a sustained spike.
2. Check instance health: CPU, memory, instance count. Is an instance stuck or
   the instance type overloaded?
3. Check the endpoint status (InService? any instance failures or scaling events?).
4. Determine the likely cause: cold start, instance saturation, or a slow model
   (e.g. a bad deploy).
5. Decide the path: wait out a cold start, scale up, or roll back.

**Containment Options**
- Option A — graceful degradation (no downtime): if the spike is a transient cold
  start or mild load, do not take the endpoint down — keep it serving and scale up
  the instance count to spread the load and bring p95 back down. The endpoint stays
  up throughout; the degradation is absorbed by adding capacity.
- Option B — rollback: if the latency spike is caused by a bad deploy (a new model
  that is slower), roll the endpoint back to the previous config (set the new
  variant's weight to 0 / restore the prior endpoint config). This is the undo
  action; the previous, known-good model resumes serving.

**Escalation**
- Trigger beyond on-call: p95 > 500 ms sustained for > 15 minutes (the P1 alarm is
  already firing), or the endpoint becoming unavailable (endpoint-down alarm).
- Who is paged: the `northstar-ml-platform-oncall` role. If unresolved after the
  on-call's 15-minute response, page the `northstar-platform-manager` role.
- Response SLA: on-call acknowledges within 15 minutes; if escalated, the platform
  manager responds within 15 minutes.

**Resolution Verification**
- The `northstar-endpoint-latency-critical` alarm returns to `OK` (p95 < 500000 µs
  for 5 periods).
- `ModelLatency` p95 is back to steady state (< 20000 µs = 20 ms).
- Instance count is stable and CPU/memory are within normal ranges.

**Post-Incident Actions** (within 24 h)
- If it was a cold start: no fix needed (expected on every deploy); note it in the
  latency SLO error-budget accounting — deploys consume the p95 budget.
- If it was a bad deploy: confirm the rollback held, document the root cause, and
  add a latency smoke-check to the CI/CD pipeline so a slow model is caught before
  it is promoted.
- If it was instance saturation: review the scaling policy and consider raising the
  initial instance count or adding a target-tracking scaling policy.
- Postmortem required: **yes** if the spike caused customer-facing impact (endpoint
  down, or p95 > 500 ms for > 15 min); **no** if it was a brief cold start that
  auto-resolved without impact.
