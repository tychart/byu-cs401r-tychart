# Lab 6 — Handoff

Snapshot: 2026-11-28, end of session. A fresh session should start here and
follow `docs/lab6-plan.md` (the plan of record) — this file is the current
state plus the exact next commands, so a new conversation needs no history.

## Position

| Item | State |
| --- | --- |
| Starter kit | Integrated, committed (`0277269`), pushed to `main` |
| Prereq 0 — t3.medium processing quota | Verified **10** (handout's reference account had 4) |
| Prereq 2 — `ModelMonitorExecution` role | **Done**: `arn:aws:iam::345594594463:role/northstar-dev-ModelMonitorExecution` (applied + verified via `aws iam get-policy-version`, 2026-11-28) |
| Prereq 3 — `PutMetricData` grants | **Done**: MLEngineer (namespace `/aws/sagemaker/Endpoints`), DataEngineer (namespace `Glue`), verified live (2026-11-28) |
| Endpoint | **Down** (no endpoints in the account) |
| Dev stack | Paused (NAT off). Plan/apply with `-var enable_nat_gateway=false` |
| Model registry | `northstar-churn-models`: 9 packages, **v7/v8/v9 Approved** |
| `drift_direction()` | **Stub** — implement it (Task 1) before any billable work |
| Tasks 2–5 (docs only) | Not started — write them during the live session |
| Evidence files | None yet: `docs/lab6-monitoring-output.txt`, `docs/lab6-teardown-output.txt` |
| Git | `main` = `0277269`; no tag. Working tree may hold the IAM terraform changes (applied, uncommitted) — commit before the live session |

## Environment facts

- Account `345594594463`, region `us-east-1`, profile `tf` (delegates to
  `default`; `aws login --profile default` when expired, ~12 h sessions).
- Data bucket: `northstar-dev-data-345594594463`
- Endpoint name (when up): `northstar-churn-prod` (champion 90 / canary 10)
- Instance: `ml.t2.medium` (script default; m5.large would cost 2×)
- Drift job instance: `ml.t3.medium`
- Model package for deployment: v9 — `arn:aws:sagemaker:us-east-1:345594594463:model-package/northstar-churn-models/9`
- Roles: MLEngineer `arn:aws:iam::345594594463:role/northstar-dev-MLEngineer`, ModelMonitorExecution `arn:aws:iam::345594594463:role/northstar-dev-ModelMonitorExecution`
- Custom metrics must land in namespace `NorthStar/ChurnModel` (evidence block queries exactly that)
- CloudWatch alarm names must contain `northstar` (evidence + teardown find them by that string)
- Python: `uv run python` (repo venv), never bare `python3`

## Next sequence (copy-paste from the plan)

1. **Commit the IAM changes first** (working tree):
   ```bash
   git add infrastructure/modules/iam/ && git commit -m "Lab 6: add ModelMonitorExecution role + PutMetricData grants"
   ```
2. **Preflight** (free):
   ```bash
   bash scripts/preflight-lab6.sh
   ```
3. **Implement `drift_direction()`** in `monitoring/evidently_drift.py`
   (PSI: value > threshold; KS: value < threshold) and test against the
   synthetic table in the file header.
4. **Baseline** (free): download `features/customers/` parquet from S3, write
   `monitoring/baseline/baseline.csv` (11 FEATURE_COLUMNS), upload to
   `s3://northstar-dev-data-345594594463/monitoring/baseline/`.
5. **Deploy endpoint** (billable, ~7 min):
   ```bash
   uv run python deployment/configs/canary_deploy_realtime.py \
     --model-package-arn arn:aws:sagemaker:us-east-1:345594594463:model-package/northstar-churn-models/9 \
     --role-arn arn:aws:iam::345594594463:role/northstar-dev-MLEngineer
   ```
6. **Traffic**: send ≥ 500 distinct rows (one row per invoke; see plan §4.3),
   wait ~5 min, confirm capture objects under
   `s3://northstar-dev-data-345594594463/datacapture/northstar-churn-prod/champion/`.
7. **Drift job** (billable ~2 min):
   ```bash
   uv run python monitoring/run_evidently_job.py \
     --bucket northstar-dev-data-345594594463 \
     --role-arn arn:aws:iam::345594594463:role/northstar-dev-ModelMonitorExecution \
     --endpoint northstar-churn-prod --variant champion
   ```
   Verify `captured_records` ≥ 500 and `underpowered_window: false`.
8. **Publish metrics** from the laptop (`monitoring/publish_metrics.py`):
   `DriftDetected` + `ChurnAlertVolume` in `NorthStar/ChurnModel`.
9. **Dashboard** `NorthStar-AI-Platform` → export to
   `monitoring/dashboards/northstar-dashboard.json`.
10. **Tasks 2–5**: write `docs/lab6-runbook.md` (drift plan, SLOs, two runbooks
    — A: data drift, B: latency spike) and `monitoring/alerts/` (≥ 6 tiered
    alerts + escalation + ≥ 1 suppression rule).
11. **Evidence window 1** → `docs/lab6-monitoring-output.txt` (the exact block
    in plan §9, 12 sections).
12. **Teardown**: `bash scripts/teardown-lab6.sh` (no redirect) →
    `docs/lab6-teardown-output.txt` ending `TEARDOWN COMPLETE`.
13. **Evidence window 2** appended to the monitoring file (all three counts 0).
14. **Before tagging** (plan §12 checklist) → commit, `git tag lab6-submit`,
    push.

## Hard rules for the next session

- **$0.112/hr burn.** The endpoint is the entire bill; it must be torn down
  before the session ends. If the session is interrupted with the endpoint up,
  the first command of the next session is teardown.
- `teardown-lab6.sh` is self-`tee`ing `docs/lab6-teardown-output.txt` — never
  redirect it.
- The 200 smoke-test invocations from the deploy script land as ~181
  byte-identical rows in the champion capture; `load_capture` drops them. A
  window built only from that traffic is underpowered (1 distinct row) — send
  your own ≥ 500 distinct rows.
- `list-model-packages` needs `--model-package-group-name` or it looks empty.
- `ModelLatency` thresholds are in microseconds (200 ms = `200000`).
- `--statistics p95` returns nothing; use `--extended-statistics p50 p95 p99`.
- The drift job exits 0 even when drift is found — a "successful" job is a
  result, not a failure.
- No NAT needed for anything in this lab (endpoint + job both verified to work
  with the dev NAT destroyed).
- `lab6-submit` tag only after teardown and all evidence committed.
- If you need AWS login: Tyler runs `aws login --profile default` in his own
  terminal and says when it is done (the agent's device-flow prompt dies before
  he sees it).

## Context management note

The plan of record (`docs/lab6-plan.md`) is the complete runbook — a fresh
session does not need this conversation. Keep the live session to one
conversation; if context runs low mid-session, commit everything up to that
point and note the current step in the daily log, so the next session can
resume from the plan's checklist without the transcript.
