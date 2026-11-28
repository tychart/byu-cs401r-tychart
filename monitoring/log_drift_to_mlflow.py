#!/usr/bin/env python3
"""Log a completed Evidently drift run to the NorthStar MLflow App.

Lab 6 Task 1: "Also log each drift run to your MLflow App." The drift job runs
inside the sklearn container, which does not ship mlflow, so this runs from the
laptop against the artifacts the job already wrote to S3 (and which are also
committed under monitoring/reports/ and docs/lab6-evidence/).

Why bother when the numbers are in CloudWatch? CloudWatch answers "what is drift
right now"; MLflow answers "how has drift moved across runs" and puts a drift
measurement next to the training run that produced the model. It also keeps the
full HTML report, which CloudWatch cannot store.

Usage:
    uv run python monitoring/log_drift_to_mlflow.py \
        --job nsc-evidently-1795896397
"""

import argparse
import json
import os
import sys

import mlflow

# The Lab 3 MLflow App (serverless, $0/month). sagemaker-mlflow (the SigV4 auth
# plugin) is what makes an app ARN work as a tracking URI.
APP_ARN = "arn:aws:sagemaker:us-east-1:345594594463:mlflow-app/app-W4LYKOSSDJZE"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--app-arn", default=os.environ.get("MLFLOW_APP_ARN", APP_ARN))
    ap.add_argument("--job", default="nsc-evidently-1795896397")
    ap.add_argument("--summary", default="monitoring/reports/drift_violations.json")
    ap.add_argument("--report", default="docs/lab6-evidence/drift_report.html")
    ap.add_argument("--experiment", default="northstar-drift")
    args = ap.parse_args()

    s = json.load(open(args.summary))

    mlflow.set_tracking_uri(args.app_arn)
    mlflow.set_experiment(args.experiment)

    with mlflow.start_run(run_name=f"drift-{args.job}"):
        mlflow.log_params(
            {
                "baseline_records": s["baseline_records"],
                "captured_records": s["captured_records"],
                "variant": "champion",
                "job": args.job,
            }
        )
        for feat, d in s["per_feature"].items():
            mlflow.log_metric(f"{d['method']}_{feat}", d["value"])
            mlflow.log_metric(f"threshold_{feat}", d["threshold"])
        mlflow.log_metric("violation_count", s["violation_count"])
        mlflow.log_metric("underpowered_window", int(bool(s["underpowered_window"])))
        if os.path.exists(args.report):
            mlflow.log_artifact(args.report)

    print(f"logged drift-{args.job} to experiment {args.experiment}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
