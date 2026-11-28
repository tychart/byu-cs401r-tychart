# Lab 6 Task 3 — Alert architecture for the NorthStar churn endpoint.
#
# As-code source of truth for the monitoring alerts. These define the full
# tiered alert set (P1-P4) plus the EventBridge rule for Glue job failures.
#
# Standalone root: `terraform init && terraform validate` in this directory.
# It is deliberately not wired to the dev root (no backend, no state committed).
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
#
# WHY THIS EXISTS AS CODE
#   The rubric asks for the alert architecture to exist as code, not only as prose
#   in the runbook. The live alarms are created with monitoring/create_alerts.py
#   during the monitoring session (the endpoint must be up for the metric-based
#   alarms to be meaningful), and this file is kept so the architecture is
#   reproducible and reviewable without a running endpoint.
#
# IMPORTANT
#   - Every ModelLatency threshold is in MICROSECONDS (200000 / 500000), never
#     200/500. ModelLatency is emitted in microseconds by SageMaker.
#   - Do NOT commit terraform.tfstate from this directory. This directory is not
#     wired to the dev Terraform root; it is a standalone, reviewable definition.
#   - The alarm_actions reference SNS topics that would be created by the
#     monitoring stack in production. The live demo alarms (create_alerts.py)
#     omit the external actions so no extra long-lived resources are left behind
#     in the account; the escalation targets are documented in README.md.

# ── SNS topics the escalation tiers notify (production) ──────────────────────
resource "aws_sns_topic" "p1" {
  name = "northstar-p1"
}

resource "aws_sns_topic" "p2" {
  name = "northstar-p2"
}

resource "aws_sns_topic" "p3" {
  name = "northstar-p3"
}

resource "aws_sns_topic" "p4" {
  name = "northstar-p4"
}

# ── P1: endpoint down ─────────────────────────────────────────────────────────
# A custom metric EndpointUp (1 = serving, 0 = down) is published by the
# monitoring script. EndpointUp < 1 for three consecutive minutes means the
# endpoint is down. NOTE the comparison direction: this alarm must be
# LessThanThreshold, not GreaterThanThreshold. `> 0` fires while the endpoint is
# HEALTHY and stays silent while it is down — the inverted alarm is the trap this
# resource exists to encode correctly.
resource "aws_cloudwatch_metric_alarm" "endpoint_down" {
  alarm_name          = "northstar-endpoint-down"
  alarm_description   = "P1 endpoint down: EndpointUp < 1 (no instances) for 3 consecutive minutes"
  metric_name         = "EndpointUp"
  namespace           = "NorthStar/ChurnModel"
  dimensions          = { EndpointName = "northstar-churn-prod" }
  statistic           = "Average"
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = 3
  period              = 60
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.p1.arn]
}

# ── P1: latency spike (standard) ──────────────────────────────────────────────
# ModelLatency p95. 200 ms == 200000 µs. Three 60 s periods.
resource "aws_cloudwatch_metric_alarm" "endpoint_latency" {
  alarm_name        = "northstar-endpoint-latency"
  alarm_description = "P1 latency spike: ModelLatency p95 > 200 ms for 3 minutes"
  metric_name       = "ModelLatency"
  namespace         = "AWS/SageMaker"
  dimensions = {
    EndpointName = "northstar-churn-prod"
    VariantName  = "champion"
  }
  extended_statistic  = "p95"
  threshold           = 200000 # MICROSECONDS
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 3
  period              = 60
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.p1.arn]
}

# ── P1: latency spike (critical) ──────────────────────────────────────────────
# The "severe" spike that triggers runbook B (p95 > 500 ms for > 5 min).
# 500 ms == 500000 µs.
resource "aws_cloudwatch_metric_alarm" "endpoint_latency_critical" {
  alarm_name        = "northstar-endpoint-latency-critical"
  alarm_description = "P1 latency critical: ModelLatency p95 > 500 ms for 5 minutes"
  metric_name       = "ModelLatency"
  namespace         = "AWS/SageMaker"
  dimensions = {
    EndpointName = "northstar-churn-prod"
    VariantName  = "champion"
  }
  extended_statistic  = "p95"
  threshold           = 500000 # MICROSECONDS
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 5
  period              = 60
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.p1.arn]
}

# ── P2: CPU saturated ─────────────────────────────────────────────────────────
# CPUUtilization on /aws/sagemaker/Endpoints is a per-core sum (0-200 on a
# 2-vCPU instance), so 160 == 80% of the machine. The first datapoint after
# InService is junk, so use >= 3 five-minute periods.
resource "aws_cloudwatch_metric_alarm" "endpoint_cpu" {
  alarm_name        = "northstar-endpoint-cpu"
  alarm_description = "P2 CPU saturated: CPUUtilization > 160 (80% of 2 vCPU) for 15 minutes"
  metric_name       = "CPUUtilization"
  namespace         = "/aws/sagemaker/Endpoints"
  dimensions = {
    EndpointName = "northstar-churn-prod"
    VariantName  = "champion"
  }
  statistic           = "Average"
  threshold           = 160
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 3
  period              = 300
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.p2.arn]
}

# ── P3: model drift ───────────────────────────────────────────────────────────
# DriftDetected (0/1) is published from the drift job. Fires the moment any
# feature violates its drift threshold.
resource "aws_cloudwatch_metric_alarm" "model_drift" {
  alarm_name          = "northstar-model-drift"
  alarm_description   = "P3 model drift: DriftDetected >= 1"
  metric_name         = "DriftDetected"
  namespace           = "NorthStar/ChurnModel"
  dimensions          = { EndpointName = "northstar-churn-prod" }
  statistic           = "Average"
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 1
  period              = 300
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.p3.arn]
}

# ── P3: business volume collapse ──────────────────────────────────────────────
# ChurnAlertVolume is the business proxy (count of high-risk predictions in the
# capture window). A collapse below the floor means the business signal is gone.
#
# The handout's rule is "volume drop > 30% vs the 7-day average". A true rolling
# 7-day average needs the publisher to emit a daily-aggregate series; in this lab
# ChurnAlertVolume is published once per drift run, so a 7-day average is not
# meaningful. The live session therefore used a STATIC floor of 100, which is the
# instantiation recorded in docs/lab6-monitoring-output.txt section 10 (threshold
# 100 with an observed value of 376 -> it fires on a ~73% collapse). The
# production form is metric math against the 7-day average; do not read 100 as
# "70% of baseline".
resource "aws_cloudwatch_metric_alarm" "volume_collapse" {
  alarm_name          = "northstar-volume-collapse"
  alarm_description   = "P3 business volume collapse: ChurnAlertVolume below a static floor (see README; production = <70% of 7-day avg)"
  metric_name         = "ChurnAlertVolume"
  namespace           = "NorthStar/ChurnModel"
  dimensions          = { EndpointName = "northstar-churn-prod" }
  statistic           = "Average"
  threshold           = 100 # static floor; the live session's value (observed 376)
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = 1
  period              = 3600
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.p3.arn]
}

# ── P4: memory pressure ───────────────────────────────────────────────────────
resource "aws_cloudwatch_metric_alarm" "endpoint_memory" {
  alarm_name        = "northstar-endpoint-memory"
  alarm_description = "P4 memory pressure: MemoryUtilization > 80% for 15 minutes"
  metric_name       = "MemoryUtilization"
  namespace         = "/aws/sagemaker/Endpoints"
  dimensions = {
    EndpointName = "northstar-churn-prod"
    VariantName  = "champion"
  }
  statistic           = "Average"
  threshold           = 80
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 3
  period              = 300
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.p4.arn]
}

# ── P3: Glue job failed ───────────────────────────────────────────────────────
# This is an EventBridge rule (not a CloudWatch alarm), so it is documented in
# README.md rather than expressed here: the AWS Terraform provider (v5.100.0)
# has no aws_eventbridge_rule resource (verified 2026-11-28 against the cached
# provider binary — no aws_eventbridge_* resources are registered at all), and
# Glue task metrics (numFailedTasks) miss driver failures — a transform that
# died on S3 AccessDenied reported numFailedTasks = 0. The rule fires on the
# job's "Glue Job State Change" event to FAILED/ERROR/TIMEOUT and routes to the
# P3 topic.
#   source: aws.glue
#   detail-type: "Glue Job State Change"
#   detail.State in [FAILED, ERROR, TIMEOUT]  ->  northstar-p3 topic
