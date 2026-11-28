# Lab 6 — Plan of Record

Written: 2026-11-28. Handout: `instructions/lab_6_nov_28.md` (due Sat Nov 28,
midnight). Starter kit integrated at commit `0277269`.

This document is the handoff record: it contains every command, the verified
account facts, and the decision points, so a fresh session can start from the
repo without the original conversation.

## 0. Where this repo stands right now

- **Starter kit integrated** (commit `0277269`, 2026-11-28):
  `scripts/preflight-lab6.sh`, `scripts/teardown-lab6.sh`,
  `monitoring/run_evidently_job.py`, `monitoring/evidently_drift.py`,
  `deployment/configs/canary_deploy_realtime.py`. The kit's `.gitignore`/`README.md`
  were deliberately skipped (repo versions are richer); the kit ships no
  `sample.csv` — the Lab 5 file at `deployment/configs/sample.csv` is used as-is.
- **Prerequisite 2 done**: `northstar-dev-ModelMonitorExecution` role + policy +
  attachment applied and verified via the IAM API (2026-11-28). ARN:
  `arn:aws:iam::345594594463:role/northstar-dev-ModelMonitorExecution`.
- **Prerequisite 3 done**: `PutMetricData` statements added and applied —
  MLEngineer (sid `EndpointInstanceMetrics`, namespace `/aws/sagemaker/Endpoints`),
  DataEngineer (sid `GlueJobMetrics`, namespace `Glue`). Verified live.
- **Endpoint is down** — nothing billable is running. Dev stack is paused (NAT
  off, `enable_nat_gateway=false`); the endpoint works fine without the NAT (Lab 5
  ran with it destroyed).
- **Registry intact**: group `northstar-churn-models` holds 9 packages; **v7, v8,
  v9 are `Approved`**.
- **`drift_direction()` is still the stub** — that is Task 1 work, not setup.
  The launcher refuses to start a billable job while it raises `NotImplementedError`.

### Verified account facts (2026-11-28, live API)

| Fact | Value |
| --- | --- |
| Account / region | `345594594463` / `us-east-1` |
| Data bucket | `northstar-dev-data-345594594463` |
| Model package group | `northstar-churn-models` (`arn:aws:sagemaker:us-east-1:345594594463:model-package/northstar-churn-models`) |
| Approved packages | v7, v8, v9 (v8 was Lab 5 champion, v9 Lab 5 canary) |
| MLEngineer role | `arn:aws:iam::345594594463:role/northstar-dev-MLEngineer` |
| DataEngineer role | `arn:aws:iam::345594594463:role/northstar-dev-DataEngineer` |
| ModelMonitor (observer) role | `arn:aws:iam::345594594463:role/northstar-dev-ModelMonitor` |
| ModelMonitorExecution role | `arn:aws:iam::345594594463:role/northstar-dev-ModelMonitorExecution` |
| Processing quota `ml.t3.medium` (`L-0CE343FE`) | **10** (handout's reference account had 4) |
| Endpoint quota `ml.t2.medium` | 50 (Lab 5 verified) |

**Quirk to remember:** `aws sagemaker list-model-packages` with **no group
argument returns an empty list even when packages exist** — always pass
`--model-package-group-name northstar-churn-models` (or the boto3 parameter
`ModelPackageGroupName`). Verified 2026-11-28.

## 1. What the lab asks for

| Task | Points | Deliverable |
| --- | --- | --- |
| Prerequisites | — | ModelMonitorExecution role + 2 PutMetricData grants; data-capture endpoint |
| 1 — Five-layer monitoring | 35 | baseline CSV, Evidently drift job, custom metric publisher, `NorthStar-AI-Platform` dashboard |
| 2 — Drift detection plan | 15 | `docs/lab6-runbook.md` (3 required parts) |
| 3 — Alert architecture | 15 | `monitoring/alerts/` (≥6 tiered alerts, escalation, ≥1 suppression rule) |
| 4 — SLO design | 15 | `docs/lab6-runbook.md` (4 SLOs, error budgets, freeze triggers) |
| 5 — Runbooks | 20 | `docs/lab6-runbook.md` (2 runbooks, full structure) |
| Teardown | gate | `scripts/teardown-lab6.sh`, `docs/lab6-teardown-output.txt` ending `TEARDOWN COMPLETE` |

Graded by `git checkout lab6-submit`. **CLI output is the evidence.** Tasks 2–5
(65 points) need no AWS at all — do them while the endpoint is up, not after.

## 2. Cost model

| Resource | Rate | Notes |
| --- | --- | --- |
| Endpoint, 2 × `ml.t2.medium` | **$0.112/hr** | both variants bill; the only meaningful cost in this lab (burn rate ~$0.115/hr including alarms) |
| Endpoint, 2 × `ml.m5.large` | $0.230/hr | only if you override the script default — not needed in this lab |
| Evidently processing job | ~$0.0017/run | ml.t3.medium, ~2 min billable (measured 1 min 59 s) |
| CloudWatch alarms (8) | ~$0.001/hr | $0.10/alarm-month prorated |
| Custom metrics | ~$0.02 for a 3 h session | $0.30/metric-month, billed only for hours with data; 13 metrics ≈ 2¢ |
| NAT gateway | $0 here | dev stack is paused (NAT off) |

The handout's "If you…" table has one column per instance, and which one
applies depends on which instance Lab 5 left you on. **This repo's Lab 5 ran
`ml.m5.large`** (auto-scaling target), but Lab 6's deploy script defaults to
`ml.t2.medium`, so we deploy on t2.medium: no auto-scaling needed in this lab
and the 3 h session costs **$0.34** instead of $0.70.

**Do the lab in one focused session and tear down.** A 3 h session costs ~$0.34;
over night (14 h) ~$1.61; three days ~$8.27 — a forgotten endpoint breaches the
account's whole budget. Nothing billable should ever be left running between
sessions.

## 3. Prerequisites

| # | Item | State |
| --- | --- | --- |
| 0 | `ml.t3.medium` processing quota ≥ 1 | **done — verified 10** (2026-11-28) |
| 1 | Endpoint with data capture enabled | **pending — Step 4.1** |
| 2 | ModelMonitorExecution role | **done** (verified via `aws iam get-policy-version`) |
| 3 | PutMetricData grants (MLEngineer, DataEngineer) | **done** (verified via `aws iam get-policy-version`) |

## 4. Task 1 — Five-layer monitoring (35 points)

The five layers and their thresholds (from the handout):

| Layer | What | Tool | Threshold |
| --- | --- | --- | --- |
| Infrastructure | endpoint CPU, memory | CloudWatch metrics | CPU > 80% → alert |
| Pipeline | Glue job success/failure | CloudWatch Events | any failure → P3 |
| Model | data drift (PSI on top-3 features) | Evidently processing job | PSI > 0.2 → alert (metric you publish) |
| Application | inference latency p50/p95/p99 | CloudWatch metrics | p95 > 200 ms → alert (`ModelLatency` threshold `200000` — µs!) |
| Business | daily churn alert volume (proxy) | CloudWatch custom metric | volume drop > 30% vs 7-day avg → alert |

### 4.1 Roll the data-capture endpoint (billable — $0.112/hr while up)

```bash
ROLE=$(aws iam get-role --role-name northstar-dev-MLEngineer --query Role.Arn --output text)
PKG=arn:aws:sagemaker:us-east-1:345594594463:model-package/northstar-churn-models/9
uv run python deployment/configs/canary_deploy_realtime.py \
  --model-package-arn "$PKG" --role-arn "$ROLE"
```

Notes:

- Both variants point at the same package (v9) — the script takes one package ARN.
  The point of this endpoint is the capture + monitoring, not a canary comparison;
  say so in the write-up. (The script validates the package is `Approved` and
  exits otherwise.)
- Default instance `ml.t2.medium` — cheapest, has quota, **cannot** be an
  auto-scaling target (fine: this lab does not auto-scale).
- The script creates models `northstar-churn-champion`/`northstar-churn-canary`
  (deleted in the Lab 5 teardown, so they are created fresh), a new endpoint
  config with `DataCaptureConfig` on at 100%, endpoint `northstar-churn-prod` at
  90/10, the rollback alarm, then smoke-tests the canary and sends **200
  invocations of the same sample.csv row** to prove the split. Expect ~7 minutes
  to `InService`.
- **These 200 invocations are the trap:** they land as ~181 byte-identical rows
  in the champion capture window. `load_capture` drops duplicates, so they count
  as ~1 distinct record. You need a real traffic window (4.3).

### 4.2 Wait for capture, then generate a real traffic window

Capture lands under `s3://northstar-dev-data-345594594463/datacapture/northstar-churn-prod/<variant>/<yyyy>/<mm>/<dd>/<hh>/` and **lags several minutes** behind invocations. Confirm objects exist before baselining — an empty prefix fails with a confusing schema error.

Generate ≥ 500 distinct rows against the champion (90% of traffic lands there):

```bash
aws s3 cp s3://northstar-dev-data-345594594463/features/customers/ /tmp/lab6-features/
uv run python - <<'EOF'
import boto3, glob
import pandas as pd
from models.churn.churn_model import FEATURE_COLUMNS

df = pd.read_parquet(sorted(glob.glob('/tmp/lab6-features/*.parquet')))
rows = df.sample(600, random_state=42)[FEATURE_COLUMNS].astype("float")
rt = boto3.client("sagemaker-runtime", region_name="us-east-1")
for _, r in rows.iterrows():
    body = ",".join(str(v) for v in r.tolist())
    rt.invoke_endpoint(EndpointName="northstar-churn-prod",
                       ContentType="text/csv", Body=body)
print("sent 600 distinct rows")
EOF
```

One row per request (never batched). Wait ~5 minutes, then confirm:

```bash
aws s3 ls s3://northstar-dev-data-345594594463/datacapture/northstar-churn-prod/champion/ --recursive | head
```

### 4.3 Build the baseline (11 features the endpoint receives)

```bash
mkdir -p monitoring/baseline
uv run python - <<'EOF'
import glob
import pandas as pd
from models.churn.churn_model import FEATURE_COLUMNS
df = pd.read_parquet(sorted(glob.glob('/tmp/lab6-features/*.parquet')))
df[FEATURE_COLUMNS].to_csv('monitoring/baseline/baseline.csv', index=False)
print(f"baseline: {len(df)} rows x {len(FEATURE_COLUMNS)} features")
EOF
aws s3 cp monitoring/baseline/baseline.csv s3://northstar-dev-data-345594594463/monitoring/baseline/
```

`FEATURE_COLUMNS` (must match the endpoint's input order): `days_since_last_purchase`,
`customer_tenure_days`, `purchase_frequency_30d`, `purchase_frequency_90d`,
`purchase_frequency_180d`, `avg_order_value`, `total_spend_90d`, `total_lifetime_value`,
`avg_basket_size_6m`, `category_diversity_score`, `online_to_store_ratio`.
**No `churn_label`, no `churn_risk_score`** — 11 columns exactly.

### 4.4 Implement `drift_direction()` in `monitoring/evidently_drift.py`

```python
def drift_direction(method: str, value: float, threshold: float) -> bool:
    if method == "psi":
        return value > threshold   # PSI is a distance statistic: rises with drift
    if method == "ks":
        return value < threshold   # Evidently reports KS as a p-value: falls with drift
    raise ValueError(f"unknown test method: {method}")
```

Verify against the synthetic table in the file header (mean shift 0 → psi 0.0235 /
ks 0.2726; shift 15 → psi 2.3176 / ks 0.0). A one-operator loop inverts KS and
reports *no drift on maximally drifted data* with no error — the single most
dangerous defect in this lab.

### 4.5 Run the drift job

```bash
uv run python monitoring/run_evidently_job.py \
  --bucket northstar-dev-data-345594594463 \
  --role-arn arn:aws:iam::345594594463:role/northstar-dev-ModelMonitorExecution \
  --endpoint northstar-churn-prod \
  --variant champion
```

- Uses the public sklearn image `683313688378.dkr.ecr.us-east-1.amazonaws.com/sagemaker-scikit-learn:1.4-2-py312-cpu-py3` and pins `evidently==0.7.21` (the `py312` tag is load-bearing; Evidently needs Python ≥ 3.10).
- No NAT needed — the job has egress through SageMaker's managed network.
- ~2 min billable. The pip output shows `ERROR: pip's dependency resolver...` warnings about protobuf/urllib3 — **not errors**.
- Do **not** call `put-metric-data` from inside the job (unsupported urllib3). Publish from your laptop (4.6).
- Expected outcome: zero violations (capture was generated from the same features/
  data as the baseline). "Zero violations is a pass. Fabricated drift is not."

### 4.6 Publish metrics from the laptop (`monitoring/publish_metrics.py`)

Read `drift_violations.json` from S3 and call `put_metric_data`:

- **Model layer**: `DriftDetected` (numeric) in namespace `NorthStar/ChurnModel`,
  dimension `EndpointName=northstar-churn-prod`. Publish 1 when
  `drift_detected` is true, 0 otherwise — this is what the evidence block
  (section 6) queries.
- **Business layer**: `ChurnAlertVolume` (numeric) in the same namespace,
  dimension `EndpointName=northstar-churn-prod`. The handout's proxy: daily churn
  alert volume. Define the proxy concretely in the write-up (e.g., number of
  captured rows whose predicted score exceeds a threshold, per day — or the
  daily count of high-risk predictions from the captured output).

### 4.7 Create and export the dashboard

Create the CloudWatch dashboard `NorthStar-AI-Platform` with one widget per
layer (infrastructure CPU/memory, pipeline Glue, model drift, application
latency, business volume). Export it:

```bash
aws cloudwatch get-dashboard --dashboard-name NorthStar-AI-Platform \
  --query DashboardBody --output text > /tmp/dashboard.json
```

Store as `monitoring/dashboards/northstar-dashboard.json` (valid CloudWatch
dashboard JSON, ≥ 1 widget bound to a real metric per layer).

### 4.8 Log the drift run to MLflow (optional but graded-adjacent)

`docs/lab6-mlflow-runs.txt` is optional (no rubric line) but is "the record Lab 7
builds on". The handout shows the `mlflow.set_tracking_uri(APP_ARN)` +
`northstar-drift` experiment pattern; the metrics to log are in the handout's
code block (per-feature values, `violation_count`, `drift_report.html` artifact).
If the job runs the MLflow logging itself, that must go inside the container —
the sklearn image does **not** ship mlflow, so either add `pip install mlflow` to
the entrypoint or log from your laptop after the job (simpler, no container
change).

### Task 1 evidence (while the endpoint is live)

- `monitoring/baseline/baseline.csv` — header + 11 feature columns
- `monitoring/reports/drift_report.json` + `drift_violations.json` — downloaded
  from `s3://northstar-dev-data-345594594463/monitoring/reports/<job>/`
  (requirement: `captured_records` ≥ 500, `underpowered_window: false`)
- `monitoring/publish_metrics.py`
- `monitoring/dashboards/northstar-dashboard.json`

## 5. Task 2 — Drift detection plan (15 points) — in `docs/lab6-runbook.md`

Required content:

1. **Drift types most likely for this domain** — for customer churn prediction
   in retail, reference NorthStar specifics: seasonal promotions, catalog
   changes, economic shifts. (Data drift on recency/frequency features is the
   leading candidate; concept drift via the 90-day holdout lag is the slow one.)
2. **Statistical tests chosen** — for each monitored feature: test (PSI/KS/JSD),
   baseline window, threshold. The shipped `DRIFT_PLAN` is the starting point
   (PSI 0.2 on `days_since_last_purchase`, `purchase_frequency_30d`,
   `avg_order_value`; KS 0.05 on `category_diversity_score`,
   `total_spend_90d`) — it must match the plan's per-feature table.
3. **Concept drift detection** — the churn label is only observable after the
   full 90-day holdout has elapsed, so ground truth for a prediction made today
   doesn't exist until three months from now. Propose a proxy signal and state
   its lag (e.g., shift in the model score distribution over time; early return
   rate on the contacted cohort; lag ≈ 90 days minus the lead time of the proxy).

## 6. Task 3 — Alert architecture (15 points) — in `monitoring/alerts/`

≥ 6 alerts with P1–P4 severity tiers, an escalation action per tier (P1: wake
on-call + page manager; P2: on-call; P3: Slack + ticket; P4: ticket only), and
≥ 1 suppression rule naming the condition and the alerts it suppresses.

Suggested starting set (adjust to match the alerts you actually create):

| # | Alert | Metric / source | Threshold | Tier |
| --- | --- | --- | --- | --- |
| 1 | Endpoint down | `EndpointStatus` (describe-endpoint) or instance count = 0 | < 1 instance for 3 periods | P1 |
| 2 | CPU saturated | `/aws/sagemaker/Endpoints` `CPUUtilization` | > 160 (2 vCPU summed = 80% of the machine; first datapoint after InService is junk — use ≥ 3 five-minute periods) | P2 |
| 3 | Latency spike | `AWS/SageMaker` `ModelLatency` p95 (ExtendedStatistic) | > 200000 µs, 3 × 60 s | P1 |
| 4 | Model drift | custom `DriftDetected` (`NorthStar/ChurnModel`) | = 1, 1 period | P3 |
| 5 | Business volume collapse | custom `ChurnAlertVolume` | < 70% of 7-day avg | P3 |
| 6 | Glue job failed | EventBridge `Glue Job State Change` (state FAILED/ERROR/TIMEOUT) — not `numFailedTasks` | any failure event | P3 |
| 7 | Memory pressure | `/aws/sagemaker/Endpoints` `MemoryUtilization` | > 80% | P3 |

**Important (handout note 14):** Glue task metrics miss driver failures — a
transform that died on S3 AccessDenied reported `numFailedTasks` = 0. Alarm on the
job's state-change event, which is what the handout means by "CloudWatch Events".

Suppression rule (example): "suppress P3 model drift alerts during the scheduled
retraining window (pipeline runs 02:00–03:00 UTC weekdays), because the retrain
replaces the model and the score distribution legitimately shifts."

Deliverable format: alarm Terraform (in `monitoring/alerts/`) **and/or** a spec
document. Every `ModelLatency` threshold in **microseconds** (`200000`, not
`200`). Do not commit `terraform.tfstate` from that directory.

## 7. Task 4 — SLO design (15 points) — in `docs/lab6-runbook.md`

All four SLOs, each with a numeric error budget (minutes/month or events/month)
and a deployment freeze trigger:

| SLO | Target | SLI |
| --- | --- | --- |
| Availability | 99.5% | successful predictions / total requests |
| Latency (p95) | < 20 ms (`ModelLatency` ≤ 20000) | requests completing < 20 ms / total requests |
| Prediction quality | Recall@10% ≥ 0.25 on weekly sample | weekly samples passing threshold / total weekly samples |
| Fairness | recall gap across loyalty tiers ≤ 10 pp | weeks within threshold / total weeks |

Key facts for the write-up (from the handout):

- **Why 0.25 and not rounder:** ~22% positives in the population caps top-10%
  recall near 0.45; the Lab 3 reference model achieved 0.3106; Lab 4's promotion
  gate is ≥ 0.25. An SLO above the shipping gate is a broken alarm you will
  learn to ignore.
- **Why the latency SLO is 20 ms while the alert fires at 200 ms:** an SLO is a
  monthly promise spent as an error budget; the alert is the point at which you
  wake a human. Steady-state p95 on this endpoint is ~4.15 ms, so a 200 ms SLO is
  unbreachable and teaches nothing. At 20 ms there is ~5× margin, but the
  ~24,000 µs cold start on every deploy **does** breach it — that is the intended
  lesson: deploys consume error budget, which is why error budgets govern
  deployment freezes.
- **Freeze triggers must be specific conditions** (e.g., "freeze deploys while
  the latency SLO error budget is > 50% consumed in the trailing 7 days"), not
  "if SLO is at risk".

## 8. Task 5 — Runbooks (20 points) — in `docs/lab6-runbook.md`

Two runbooks, chosen from: A) data drift detected (PSI > 0.2 on
`days_since_last_purchase`), B) inference latency spike (p95 > 500 ms for > 5
min), C) Feature Store unavailable, D) fairness guardrail breach.

**Recommended: A and B** — both have real evidence from this lab's live run
(drift job + ModelLatency metrics), so every section can reference observed
numbers rather than hypotheticals.

Each runbook must fill all six sections: Detection (alert name + threshold,
secondary confirming signals), Triage (< 5 min, numbered steps), Containment
Options (A and B, one of which is a graceful-degradation fallback), Escalation
(trigger beyond on-call, who is paged — a role not a person, response SLA in
minutes), Resolution Verification (specific metric or alarm state, not "feels
normal"), Post-Incident Actions (within-24-h actions, postmortem required:
yes/no + condition).

## 9. Evidence capture — two windows

**Window 1: everything live** (after the drift job completed, publisher ran,
alarms exist, dashboard saved; before teardown). Run from the repo root:

```bash
OUT=docs/lab6-monitoring-output.txt
EP=northstar-churn-prod
ACCT=$(aws sts get-caller-identity --query Account --output text)
B=northstar-dev-data-$ACCT
NS=NorthStar/ChurnModel
S=$(python3 -c 'import datetime as d; print((d.datetime.now(d.timezone.utc)-d.timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%SZ"))')
E=$(date -u +%Y-%m-%dT%H:%M:%SZ)
cap () { echo; echo "===== $1  ($(date -u +%Y-%m-%dT%H:%M:%SZ)) ====="; }

{
  echo "Lab 6 monitoring evidence - account $ACCT"
  cap "1. Endpoint, variants, data capture"
  aws sagemaker describe-endpoint --endpoint-name $EP \
    --query '{Status:EndpointStatus,Config:EndpointConfigName,Variants:ProductionVariants[].{Name:VariantName,Weight:CurrentWeight},Capture:DataCaptureConfig}'
  cap "2. Captured objects per variant"
  for v in champion canary; do
    echo "$v: $(aws s3 ls s3://$B/datacapture/$EP/$v/ --recursive | wc -l | tr -d ' ') files"
  done
  cap "3. Baseline in S3"
  aws s3 ls s3://$B/monitoring/baseline/
  cap "4. Drift jobs"
  for j in $(aws sagemaker list-processing-jobs --name-contains nsc-evidently \
               --query 'ProcessingJobSummaries[].ProcessingJobName' --output text); do
    aws sagemaker describe-processing-job --processing-job-name $j \
      --query '{Job:ProcessingJobName,Status:ProcessingJobStatus,Role:RoleArn,Instance:ProcessingResources.ClusterConfig.InstanceType,Start:ProcessingStartTime,End:ProcessingEndTime}'
  done
  cap "5. Business layer: custom metric"
  aws cloudwatch get-metric-statistics --namespace $NS --metric-name ChurnAlertVolume \
    --dimensions Name=EndpointName,Value=$EP \
    --start-time $S --end-time $E --period 3600 --statistics Maximum
  cap "6. Model layer: drift metric"
  aws cloudwatch get-metric-statistics --namespace $NS --metric-name DriftDetected \
    --dimensions Name=EndpointName,Value=$EP \
    --start-time $S --end-time $E --period 300 --statistics Maximum \
    --query 'Datapoints[].[Timestamp,Maximum]' --output text
  cap "7. Pipeline layer: recent Glue job runs"
  for j in northstar-dev-transform northstar-dev-feature-engineer; do
    aws glue get-job-runs --job-name $j \
      --query 'JobRuns[:3].[JobName,StartedOn,JobRunState,ExecutionTime]' --output text
  done
  cap "8. Application layer: ModelLatency p50/p95/p99 on champion (MICROSECONDS)"
  aws cloudwatch get-metric-statistics --namespace AWS/SageMaker --metric-name ModelLatency \
    --dimensions Name=EndpointName,Value=$EP Name=VariantName,Value=champion \
    --start-time $S --end-time $E --period 3600 --extended-statistics p50 p95 p99 \
    --query 'Datapoints[].[Timestamp,ExtendedStatistics.p50,ExtendedStatistics.p95,ExtendedStatistics.p99]' --output text
  cap "9. Infrastructure layer: CPU and memory on champion (last 30 min, 5-min averages)"
  for m in CPUUtilization MemoryUtilization; do
    echo "-- $m"
    aws cloudwatch get-metric-statistics --namespace /aws/sagemaker/Endpoints --metric-name $m \
      --dimensions Name=EndpointName,Value=$EP Name=VariantName,Value=champion \
      --start-time $S --end-time $E --period 300 --statistics Average \
      --query 'sort_by(Datapoints,&Timestamp)[-6:].[Timestamp,Average]' --output text
  done
  cap "10. Alarms: threshold and state"
  aws cloudwatch describe-alarms \
    --query 'MetricAlarms[?contains(AlarmName,`northstar`)].[AlarmName,MetricName,Threshold,StateValue]' --output text
  cap "11. Dashboard"
  aws cloudwatch list-dashboards --dashboard-name-prefix NorthStar-AI-Platform \
    --query 'DashboardEntries[].[DashboardName,LastModified]' --output text
} 2>&1 | tee "$OUT"
```

- The publisher **must** write to namespace `NorthStar/ChurnModel` with metric
  names `ChurnAlertVolume` and `DriftDetected` (sections 5–6 query exactly
  those).
- Sections 5–9 pass dimensions as separate arguments on purpose (zsh doesn't split
  `--dimensions $D`).
- Percentiles need `--extended-statistics`; `--statistics p95` returns nothing.
- Name every alarm `northstar*` — section 10 and the teardown script both find
  alarms by that string.

**Window 2: after teardown.** `bash scripts/teardown-lab6.sh` writes
`docs/lab6-teardown-output.txt`. Then append:

```bash
{
  cap "12. After teardown: live API"
  echo "endpoints:               $(aws sagemaker list-endpoints --query 'Endpoints[].EndpointName' --output text | wc -w | tr -d ' ')"
  echo "running processing jobs: $(aws sagemaker list-processing-jobs --status-equals InProgress --query 'ProcessingJobSummaries[].ProcessingJobName' --output text | wc -w | tr -d ' ')"
  echo "northstar alarms:        $(aws cloudwatch describe-alarms --query 'MetricAlarms[?contains(AlarmName,`northstar`)].AlarmName' --output text | wc -w | tr -d ' ')"
} 2>&1 | tee -a "$OUT"
```

All three must read `0`.

## 10. Teardown

```bash
bash scripts/teardown-lab6.sh
```

- **No redirect** — it `tee`s `docs/lab6-teardown-output.txt` itself (two writers
  would garble the file, as happened in Labs 3 and 5).
- Stops in-flight processing jobs first, then deletes the endpoint, endpoint
  configs, models, alarms, and any Lab 5 scaling target.
- Must end with `TEARDOWN COMPLETE` and every region `clean`.
- Custom CloudWatch metrics cannot be deleted — they expire after 15 months and
  cost nothing once you stop publishing. That is expected.

## 11. Traps (do not rediscover)

From the handout (all verified by previous runs):

1. PSI and KS move in opposite directions — the single most dangerous defect.
2. Processing-job quota is 0 for every non-burstable instance; only
   `ml.t3.{medium,large,xlarge}` have a non-zero default. Here: t3.medium = 10.
3. `ModelLatency` is in microseconds. 200 ms = `200000`.
4. Cold start is ~6× steady-state latency (~24,000 µs vs ~4,150 µs) — a
   1-period alarm trips on your own deploy.
5. Endpoint configs are immutable — capture cannot be added to a running
   endpoint; roll a new config.
6. Endpoints bill hourly until deleted. Weight 0 stops serving, not billing.
7. Any timer you build outlives your endpoint — delete it explicitly in teardown.
8. Burstable instances cannot be auto-scaling targets.
9. IAM propagation lag ~30 s — re-running immediately shows the old error.
10. Non-ASCII in AWS-facing `description` fields — keep them ASCII.
11. Console lags the live API by hours — verify against the API.
12. Auto-scaling does NOT orphan scalable targets on endpoint deletion — do not
    "fix" that.
13. Your own test traffic is in the capture — `load_capture` drops byte-identical
    payloads and prints how many; read that line.
14. Glue task metrics miss driver failures — alarm on state-change events.
15. No metrics ≠ healthy — an empty namespace means a missing permission (Prereq 3).
16. `CPUUtilization` is a per-core sum (0–200% on 2-vCPU instances) and the first
    minute after InService is junk (read 1,101% on the reference run).

Repo-specific (verified 2026-11-28):

- `aws sagemaker list-model-packages` **without** `--model-package-group-name`
  returns an empty list even when the group has packages. Use the group name.
- The dev stack is paused (NAT off). The endpoint and the drift job do not need
  the NAT — the Lab 5 endpoint run completed with the NAT destroyed.
- `S3DataCaptureWrite` and the `processed_$folder$`/`features_$folder$` keys are
  already in the MLEngineer/DataEngineer policies from Labs 5/2 — nothing to add.
- The kit does not ship `sample.csv`; the Lab 5 one at
  `deployment/configs/sample.csv` is the correct file (restorable via
  `git checkout lab5-submit -- deployment/configs/sample.csv`).
- The processing quota here is 10, not the handout's reference value of 4 — the
  handout's "you have no other choice" narrative is unchanged, but the number is
  different.

## 12. Master checklist

**Before the live session (free):**

- [ ] `aws sts get-caller-identity` works (re-login if expired)
- [ ] `bash scripts/preflight-lab6.sh` passes (capture, role, quota, cost guard)
- [ ] `drift_direction()` implemented and locally tested against the synthetic table
- [ ] Baseline CSV built (`monitoring/baseline/baseline.csv`, 11 columns) and uploaded
- [ ] Tasks 2–5 docs written (they need no AWS — write them while the endpoint is up)

**Live session (billable — $0.112/hr):**

- [ ] Roll endpoint with capture (`canary_deploy_realtime.py`), ~7 min to InService
- [ ] Send ≥ 500 distinct rows; confirm capture objects in S3
- [ ] Launch drift job; verify `Completed`, `captured_records` ≥ 500, `underpowered_window: false`
- [ ] Download `drift_report.json` + `drift_violations.json` to `monitoring/reports/`
- [ ] Write and run `monitoring/publish_metrics.py`
- [ ] Create `NorthStar-AI-Platform` dashboard; export JSON to `monitoring/dashboards/`
- [ ] Create Task 3 alarms (verify they appear in `describe-alarms` with right thresholds)
- [ ] Window 1 evidence block → `docs/lab6-monitoring-output.txt` (12 sections)
- [ ] `bash scripts/teardown-lab6.sh` (no redirect) → `docs/lab6-teardown-output.txt`
- [ ] Window 2 block appended (all three counts = 0)

**Before tagging:**

- [ ] `grep -c '^===== ' docs/lab6-monitoring-output.txt` → 12
- [ ] `head -1 monitoring/baseline/baseline.csv | tr ',' '\n' | wc -l` → 11
- [ ] `grep -c 'raise NotImplementedError' monitoring/evidently_drift.py` → 0
- [ ] `drift_violations.json` parses with `captured_records`, `underpowered_window`, `violation_count`
- [ ] `northstar-dashboard.json` has widget count
- [ ] `grep -rn --include='*.tf' -E '(metric_name|threshold) *=' monitoring/alerts/` → every ModelLatency: 200000 / 500000
- [ ] `grep 'TEARDOWN COMPLETE' docs/lab6-teardown-output.txt`
- [ ] `bash scripts/check-secrets.sh` → CLEAN
- [ ] `git status --short monitoring/alerts/` → no terraform.tfstate
- [ ] `git add docs/ monitoring/ infrastructure/modules/iam/`
- [ ] `git commit -m "Lab 6: monitoring, alerts, SLOs, runbooks, evidence"`
- [ ] `git tag lab6-submit && git push origin main lab6-submit`

## 13. Decisions already made (this session)

- Use the starter kit's `canary_deploy_realtime.py` with the default
  `ml.t2.medium` (cheapest; no auto-scaling needed in this lab).
- Both variants point at package v9 (the script takes one package ARN for both).
- Drift job analyzes the **champion** variant (90% of traffic → ≥ 500 distinct
  rows).
- Runbooks: scenarios A (data drift) and B (latency spike) — both have live
  evidence in this run.
- The docs-only tasks (2–5) are written during the live session, not after.
