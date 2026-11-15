#!/usr/bin/env bash
# rollback-action.sh
# Lab 5: the canary rollback, as code.
#
# Shifting the canary to DesiredWeight 0 stops it SERVING but leaves its
# instance provisioned and billing at the hourly endpoint rate. Only
# `delete-endpoint` stops the charge - see scripts/teardown-lab5.sh.
#
# The call reports the endpoint as `Updating` for about 90 seconds; it keeps
# serving the whole time and drops no requests. Wait for InService before
# capturing evidence.
#
# Usage: bash deployment/configs/rollback-action.sh
set -euo pipefail

ENDPOINT="${ENDPOINT:-northstar-churn-prod}"

echo "Rolling back: champion 100%, canary 0% on ${ENDPOINT}"
aws sagemaker update-endpoint-weights-and-capacities \
  --endpoint-name "$ENDPOINT" \
  --desired-weights-and-capacities '[
    {"VariantName": "champion", "DesiredWeight": 100},
    {"VariantName": "canary",   "DesiredWeight": 0}
  ]'

echo "Waiting for ${ENDPOINT} to return to InService (about 90 seconds)..."
aws sagemaker wait endpoint-in-service --endpoint-name "$ENDPOINT"

echo "Current weights:"
aws sagemaker describe-endpoint --endpoint-name "$ENDPOINT" \
  --query 'ProductionVariants[].[VariantName,CurrentWeight]' --output text
