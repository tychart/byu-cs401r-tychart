"""
NorthStar — publish the two custom CloudWatch metrics the drift job produces.

Lab 6 Task 1, model + business layers. Run this FROM YOUR LAPTOP after the
Evidently processing job completes (run_evidently_job.py has already pulled
drift_violations.json back to the console, but the authoritative copy lives in
S3, so we read it from there).

Why from the laptop and not inside the job:
    The sklearn container's pip environment has a urllib3 version that cannot
    talk to the CloudWatch API the way we need, so `put-metric-data` from inside
    the container is not supported. Publishing from the laptop (boto3, full
    permissions) is the supported path. The job writes its summary to S3; this
    script reads it and publishes.

What it publishes (namespace NorthStar/ChurnModel, dimension EndpointName):

    DriftDetected      numeric  1 when the drift job found any violation, else 0.
                       This is the MODEL-layer signal the evidence block (section
                       6) and the "Model drift" P3 alert query.
    ChurnAlertVolume   numeric  the business-layer proxy for "daily churn alert
                       volume": the count of captured inference rows whose
                       predicted churn probability is at or above the alert
                       threshold (0.5). A rising or collapsing volume is the
                       business-level drift signal; a collapse (drop > 30% vs the
                       7-day average) is the P3 "business volume collapse" alert.

    The captured output for this endpoint is a single churn probability (0..1),
    one float per captured row, so the volume is a real count of high-risk
    predictions, not a guess. The threshold (0.5) is the model's decision
    boundary and is documented in docs/lab6-runbook.md.

Usage:
    uv run python monitoring/publish_metrics.py \
        --bucket northstar-dev-data-345594594463 \
        --endpoint northstar-churn-prod \
        --variant champion \
        --drift-key monitoring/reports/nsc-evidently-<ts>/drift_violations.json
"""

import argparse
import glob
import json
import os
import sys

import boto3

NAMESPACE = "NorthStar/ChurnModel"
REGION = "us-east-1"
ENDPOINT_OUTPUT_KEY = "captureData"  # each capture record lives here


def read_drift_violations(s3, bucket, key):
    """Read the drift job's summary JSON from S3 and return the drift flag."""
    obj = s3.get_object(Bucket=bucket, Key=key)
    summary = json.loads(obj["Body"].read().decode())
    drift = bool(summary.get("drift_detected", False))
    print(f"drift_violations.json: drift_detected={drift} "
          f"violations={summary.get('violation_count')} "
          f"captured_records={summary.get('captured_records')} "
          f"underpowered_window={summary.get('underpowered_window')}")
    return drift


def count_high_risk_capture(s3, bucket, endpoint, variant, threshold):
    """Count captured rows whose model output (churn probability) >= threshold.

    Capture is partitioned per variant:
        datacapture/<endpoint>/<variant>/<yyyy>/<mm>/<dd>/<hh>/*.jsonl
    Each record:
        {"captureData": {"endpointInput": {"data": "..."},
                         "endpointOutput": {"data": "0.73"}},
         "eventMetadata": {...}}
    The output is a single float (the predicted churn probability). We count the
    rows at or above the alert threshold; that count IS the churn alert volume.
    """
    prefix = f"datacapture/{endpoint}/{variant}/"
    paginator = s3.get_paginator("list_objects_v2")
    count = 0
    total = 0
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if not (key.endswith(".jsonl") or key.endswith(".json")):
                continue
            body = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode()
            for line in body.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                out = rec.get("captureData", {}).get("endpointOutput", {})
                raw = out.get("data")
                if raw is None:
                    continue
                try:
                    prob = float(str(raw).strip())
                except (ValueError, TypeError):
                    continue
                total += 1
                if prob >= threshold:
                    count += 1
    print(f"capture window: {total} rows with a numeric output, "
          f"{count} with predicted probability >= {threshold}")
    return count


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--endpoint", default="northstar-churn-prod")
    ap.add_argument("--variant", default="champion",
                    help="The variant whose capture you analysed in the drift job")
    ap.add_argument("--drift-key", required=True,
                    help="S3 key of drift_violations.json from the processing job")
    ap.add_argument("--churn-threshold", type=float, default=0.5,
                    help="Predicted probability at/above which a row counts as a "
                         "churn alert (the model's decision boundary)")
    ap.add_argument("--region", default=REGION)
    args = ap.parse_args()

    s3 = boto3.client("s3", region_name=args.region)
    cw = boto3.client("cloudwatch", region_name=args.region)
    sm = boto3.client("sagemaker", region_name=args.region)

    drift = read_drift_violations(s3, args.bucket, args.drift_key)
    volume = count_high_risk_capture(s3, args.bucket, args.endpoint,
                                     args.variant, args.churn_threshold)

    # Endpoint availability: 1 = InService, 0 = otherwise.
    ep_status = sm.describe_endpoint(EndpointName=args.endpoint)["EndpointStatus"]
    endpoint_up = 1.0 if ep_status == "InService" else 0.0
    print(f"endpoint {args.endpoint} status: {ep_status} (EndpointUp={endpoint_up})")

    dims = [{"Name": "EndpointName", "Value": args.endpoint}]

    cw.put_metric_data(
        Namespace=NAMESPACE,
        MetricData=[
            {
                "MetricName": "DriftDetected",
                "Dimensions": dims,
                "Value": float(drift),
                "Unit": "Count",
            },
            {
                "MetricName": "ChurnAlertVolume",
                "Dimensions": dims,
                "Value": float(volume),
                "Unit": "Count",
            },
            {
                "MetricName": "EndpointUp",
                "Dimensions": dims,
                "Value": endpoint_up,
                "Unit": "Count",
            },
        ],
    )
    print(f"published DriftDetected={float(drift)} -> {NAMESPACE}")
    print(f"published ChurnAlertVolume={float(volume)} -> {NAMESPACE}")
    print(f"published EndpointUp={endpoint_up} -> {NAMESPACE}")

    print(f"\nDone. Query them with:")
    print(f"  aws cloudwatch get-metric-statistics --namespace {NAMESPACE} "
          f"--metric-name DriftDetected --dimensions "
          f"Name=EndpointName,Value={args.endpoint} "
          f"--period 300 --statistics Maximum")
    return 0


if __name__ == "__main__":
    sys.exit(main())
