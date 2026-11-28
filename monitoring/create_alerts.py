#!/usr/bin/env python3
"""Create the Lab 6 Task 3 CloudWatch alarms for the NorthStar churn endpoint.

This is the live-creation path for the alert architecture documented in
monitoring/alerts/README.md and defined in monitoring/alerts/alerts.tf.

Why boto3 instead of Terraform?
  The two ModelLatency alarms use the p95 *extended* statistic, which is set via
  the ``ExtendedStatistic`` API field. (The Terraform resource exposes it as
  ``extended_statistic`` too, but we keep the live-creation path in the API so it
  is self-contained and does not require a Terraform root/backend/state.) The
  Glue failure alert is an EventBridge rule and is NOT created here — it is
  documented in the spec doc because the AWS Terraform provider (v5.100.0) has no
  ``aws_eventbridge_rule`` resource.

The external alarm actions (SNS topics for the P1-P4 escalation targets) are
intentionally omitted here so the monitoring session does not leave orphaned
long-lived resources behind. The escalation routing is documented in
monitoring/alerts/README.md and expressed in alerts.tf.

Run (from the repo root, with AWS_PROFILE=tf set):
    uv run python monitoring/create_alerts.py
    uv run python monitoring/create_alerts.py --volume-threshold 70
"""

import argparse
import json
import sys

import boto3
from botocore.exceptions import ClientError

ENDPOINT = "northstar-churn-prod"
NS = "NorthStar/ChurnModel"
SAGEMAKER_NS = "AWS/SageMaker"
SM_NS = "/aws/sagemaker/Endpoints"

# Each alert: a dict of the exact PutMetricAlarm parameters (no alarm_actions).
# The volume-collapse threshold is injected at runtime so it can be tuned to the
# observed baseline. The default is a STATIC floor: ChurnAlertVolume is published
# once per drift run, so a rolling 7-day average is not meaningful in this lab.
# The production rule is a >30% drop against the 7-day average (metric math);
# see monitoring/alerts/README.md.
def build_alerts(volume_threshold: int) -> list[dict]:
    return [
        {
            "AlarmName": "northstar-endpoint-down",
            "AlarmDescription": "P1 endpoint down: EndpointUp < 1 (no instances) for 3 consecutive minutes",
            "MetricName": "EndpointUp",
            "Namespace": NS,
            "Dimensions": [{"Name": "EndpointName", "Value": ENDPOINT}],
            "Statistic": "Average",
            "Threshold": 1,
            "ComparisonOperator": "LessThanThreshold",
            "EvaluationPeriods": 3,
            "Period": 60,
            "TreatMissingData": "notBreaching",
        },
        {
            "AlarmName": "northstar-endpoint-latency",
            "AlarmDescription": "P1 latency spike: ModelLatency p95 > 200 ms (200000 µs) for 3 minutes",
            "MetricName": "ModelLatency",
            "Namespace": SAGEMAKER_NS,
            "Dimensions": [
                {"Name": "EndpointName", "Value": ENDPOINT},
                {"Name": "VariantName", "Value": "champion"},
            ],
            "ExtendedStatistic": "p95",
            "Threshold": 200000,  # MICROSECONDS (never 200)
            "ComparisonOperator": "GreaterThanThreshold",
            "EvaluationPeriods": 3,
            "Period": 60,
            "TreatMissingData": "notBreaching",
        },
        {
            "AlarmName": "northstar-endpoint-latency-critical",
            "AlarmDescription": "P1 latency critical: ModelLatency p95 > 500 ms (500000 µs) for 5 minutes",
            "MetricName": "ModelLatency",
            "Namespace": SAGEMAKER_NS,
            "Dimensions": [
                {"Name": "EndpointName", "Value": ENDPOINT},
                {"Name": "VariantName", "Value": "champion"},
            ],
            "ExtendedStatistic": "p95",
            "Threshold": 500000,  # MICROSECONDS (never 500)
            "ComparisonOperator": "GreaterThanThreshold",
            "EvaluationPeriods": 5,
            "Period": 60,
            "TreatMissingData": "notBreaching",
        },
        {
            "AlarmName": "northstar-endpoint-cpu",
            "AlarmDescription": "P2 CPU saturated: CPUUtilization > 160 (80% of 2 vCPU) for 15 minutes",
            "MetricName": "CPUUtilization",
            "Namespace": SM_NS,
            "Dimensions": [
                {"Name": "EndpointName", "Value": ENDPOINT},
                {"Name": "VariantName", "Value": "champion"},
            ],
            "Statistic": "Average",
            "Threshold": 160,
            "ComparisonOperator": "GreaterThanThreshold",
            "EvaluationPeriods": 3,
            "Period": 300,
            "TreatMissingData": "notBreaching",
        },
        {
            "AlarmName": "northstar-model-drift",
            "AlarmDescription": "P3 model drift: DriftDetected >= 1",
            "MetricName": "DriftDetected",
            "Namespace": NS,
            "Dimensions": [{"Name": "EndpointName", "Value": ENDPOINT}],
            "Statistic": "Average",
            "Threshold": 1,
            "ComparisonOperator": "GreaterThanOrEqualToThreshold",
            "EvaluationPeriods": 1,
            "Period": 300,
            "TreatMissingData": "notBreaching",
        },
        {
            "AlarmName": "northstar-volume-collapse",
            "AlarmDescription": "P3 business volume collapse: ChurnAlertVolume below baseline",
            "MetricName": "ChurnAlertVolume",
            "Namespace": NS,
            "Dimensions": [{"Name": "EndpointName", "Value": ENDPOINT}],
            "Statistic": "Average",
            "Threshold": volume_threshold,
            "ComparisonOperator": "LessThanThreshold",
            "EvaluationPeriods": 1,
            "Period": 3600,
            "TreatMissingData": "notBreaching",
        },
        {
            "AlarmName": "northstar-endpoint-memory",
            "AlarmDescription": "P4 memory pressure: MemoryUtilization > 80% for 15 minutes",
            "MetricName": "MemoryUtilization",
            "Namespace": SM_NS,
            "Dimensions": [
                {"Name": "EndpointName", "Value": ENDPOINT},
                {"Name": "VariantName", "Value": "champion"},
            ],
            "Statistic": "Average",
            "Threshold": 80,
            "ComparisonOperator": "GreaterThanThreshold",
            "EvaluationPeriods": 3,
            "Period": 300,
            "TreatMissingData": "notBreaching",
        },
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the Lab 6 monitoring alarms")
    parser.add_argument(
        "--volume-threshold",
        type=int,
        default=100,
        help="ChurnAlertVolume collapse floor (static stand-in for the <70%% of "
        "7-day-average rule; see monitoring/alerts/README.md). Default 100.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print the alerts without creating them")
    args = parser.parse_args()

    alerts = build_alerts(args.volume_threshold)

    if args.dry_run:
        for a in alerts:
            print(
                f"would create {a['AlarmName']}: metric={a['MetricName']} "
                f"ns={a['Namespace']} threshold={a['Threshold']} "
                f"cmp={a['ComparisonOperator']} "
                f"{'extended=p95' if 'ExtendedStatistic' in a else 'stat=Average'}"
            )
        return 0

    client = boto3.client("cloudwatch")
    for a in alerts:
        try:
            client.put_metric_alarm(**a)
            print(f"created: {a['AlarmName']}")
        except ClientError as e:
            print(f"ERROR creating {a['AlarmName']}: {e}", file=sys.stderr)
            return 1

    print("\nAll alarms created. Verify with:")
    print(
        "  aws cloudwatch describe-alarms \\\n"
        "    --query 'MetricAlarms[?contains(AlarmName,`northstar`)].[AlarmName,MetricName,Threshold,StateValue]' \n"
        "    --output text"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
