# Lab 6 Task 3 — Alert Architecture (spec document)

This document is the authoritative description of the monitoring alert
architecture for the NorthStar churn endpoint (`northstar-churn-prod`). The
matching as-code Terraform lives in [`alerts.tf`](alerts.tf); the live alarms
are created with [`../create_alerts.py`](../create_alerts.py) during the
monitoring session.

> **Why both a spec doc and Terraform?** `alerts.tf` is the reproducible as-code
> for every CloudWatch alarm (the two `ModelLatency` p95 alarms use the
> `extended_statistic` field, which the resource supports) and for the SNS topics
> per tier. The one thing it cannot express on this account is the
> `aws_eventbridge_rule` resource: the cached `aws` provider (v5.100.0) registers
> no `aws_eventbridge_*` resources at all, so the Glue failure alert is an
> EventBridge rule documented here. The spec doc is the complete, reviewable
> architecture; `alerts.tf` is the reproducible as-code for the expressible
> subset.

## Alert catalogue

| # | Alert name | Metric (namespace) | Threshold | Comparison / window | Tier | Escalation action |
|---|-----------|--------------------|-----------|---------------------|------|-------------------|
| 1 | `northstar-endpoint-down` | `EndpointUp` (`NorthStar/ChurnModel`) | 1 | `<` 1, 3 × 60 s | **P1** | Wake on-call + page manager |
| 2 | `northstar-endpoint-latency` | `ModelLatency` (`AWS/SageMaker`) p95 | 200000 µs (200 ms) | `>` , 3 × 60 s | **P1** | Wake on-call + page manager |
| 3 | `northstar-endpoint-latency-critical` | `ModelLatency` (`AWS/SageMaker`) p95 | 500000 µs (500 ms) | `>` , 5 × 60 s | **P1** | Wake on-call + page manager |
| 4 | `northstar-endpoint-cpu` | `CPUUtilization` (`/aws/sagemaker/Endpoints`) | 160 (80% of 2 vCPU) | `>` , 3 × 300 s | **P2** | Page on-call |
| 5 | `northstar-model-drift` | `DriftDetected` (`NorthStar/ChurnModel`) | 1 | `>=` , 1 × 300 s | **P3** | Slack + open ticket |
| 6 | `northstar-volume-collapse` | `ChurnAlertVolume` (`NorthStar/ChurnModel`) | 100 (see note) | `<` , 1 × 3600 s | **P3** | Slack + open ticket |
| 7 | `northstar-glue-job-failed` | EventBridge: Glue `Job State Change` → FAILED/ERROR/TIMEOUT | — | any event | **P3** | Slack + open ticket |
| 8 | `northstar-endpoint-memory` | `MemoryUtilization` (`/aws/sagemaker/Endpoints`) | 80 | `>` , 3 × 300 s | **P4** | Open ticket only |

All `ModelLatency` thresholds are in **microseconds** (200000 = 200 ms,
500000 = 500 ms). SageMaker emits `ModelLatency` in µs — writing `200` would make
the alarm fire on every normal request (a 200 ms p95 is the *normal* operating
point here, not a breach).

`EndpointUp` is 1 while serving and 0 while down, so alarm #1 is
`LessThanThreshold` on 1. A `GreaterThanThreshold` on 0 is the inverted alarm: it
fires while the endpoint is healthy and stays silent while it is down.

**Note on alert #6 (`northstar-volume-collapse`).** The handout's rule is a >30%
drop against a 7-day average. `ChurnAlertVolume` is published once per drift run
in this lab, so a rolling 7-day average is not meaningful. The live session used a
static floor of 100 against an observed 376 (docs/lab6-monitoring-output.txt
section 10), i.e. it fires on a ~73% collapse. The production form is metric math
against the 7-day average; do not read 100 as "70% of baseline".

### Tier notes
- **P1** (endpoint down, latency spike, latency critical) — customer-facing
  service is degraded or gone. These are the ones that match the rollback
  alarm the deploy script already creates.
- **P2** (CPU saturated) — the instance is running hot but still serving; needs
  a human to triage before it tips into P1.
- **P3** (drift, volume collapse, Glue failure) — the model or the pipeline is
  degrading but the endpoint is up; a ticket is the right response, not a page.
- **P4** (memory pressure) — an early-warning signal; log a ticket, don't page.

## Escalation action per tier

| Tier | Action |
|------|--------|
| **P1** | Wake the on-call engineer **and** page the manager. (SNS `northstar-p1` → PagerDuty + SMS.) |
| **P2** | Page the on-call engineer. (SNS `northstar-p2` → PagerDuty.) |
| **P3** | Post to the Slack `#northstar-ml` channel **and** open a Jira ticket. (SNS `northstar-p3` → Slack + Jira webhook.) |
| **P4** | Open a Jira ticket only (no page, no Slack). (SNS `northstar-p4` → Jira webhook.) |

Each CloudWatch alarm routes to the SNS topic for its tier (`alarm_actions` in
`alerts.tf`). The live demo alarms created by `create_alerts.py` omit the external
actions so no extra long-lived resources are left in the account; the escalation
targets are configured in production.

## Suppression rule

**Rule: suppress the P3 model-drift and volume-collapse alarms during the
scheduled model-retraining window.**

- **Condition:** the window is `02:00–03:00 UTC, Mon–Fri`. During this window the
  scheduled retraining job replaces the champion model, so the score distribution
  legitimately shifts for the first hours after the swap. Drift and volume
  alarms would fire spuriously against the freshly-retrained scores.
- **Alerts suppressed:** `northstar-model-drift` and `northstar-volume-collapse`.
- **Implementation:** the drift run is operator-triggered (there is deliberately
  no timer — a scheduler would keep launching billable jobs after the endpoint is
  gone, trap 7), and the operator does not publish a `DriftDetected=1` datapoint
  while the model is mid-swap; and the two P3 alarms are routed through the SNS
  topic `northstar-p3`, whose downstream filter drops events that land in the
  retraining window. This is the cleanest suppression because it is anchored to the
  cause (the retrain), not to a calendar check on the alarm itself.

## Verification

After the live alarms are created, confirm each appears in CloudWatch:

```bash
aws cloudwatch describe-alarms \
  --query 'MetricAlarms[?contains(AlarmName,`northstar`)].[AlarmName,MetricName,Threshold,StateValue]' \
  --output text
```

Expected: all 7 CloudWatch alarms listed with the thresholds above. The
EventBridge rule (`northstar-glue-job-failed`) is verified separately with
`aws events list-rules --query 'Rules[?contains(Name,`northstar`)].[Name,State]'`.
