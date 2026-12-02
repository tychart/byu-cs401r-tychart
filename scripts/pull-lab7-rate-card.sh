#!/usr/bin/env bash
# Pull the published us-east-1 prices for every resource the NorthStar platform
# actually uses, for Lab 7 (unit economics).
#
# `aws pricing get-products` is free and needs no quota. Its endpoint exists ONLY
# in us-east-1 / ap-south-1, so --region selects the API endpoint while the
# `regionCode` filter selects what is being priced. They are different things.
#
# Filters are on `usagetype`, not `productFamily`, on purpose: a family filter
# ("Machine Learning") also returns Augmented AI / MTurk task prices, and a
# storage filter returns S3 Tables and Vectors storage. usageType is the exact
# dimension that appears on the bill.
#
# The script prints every price dimension it gets. The Price List API does not
# tell you which tier is yours — CW:MetricMonitorUsage returns $0.30, $0.10,
# $0.05 AND $0.02 — so the description field has to be read, not skipped.
#
# Usage: AWS_PROFILE=tf bash scripts/pull-lab7-rate-card.sh
set -euo pipefail

# price <service-code> <usagetype>
price() {
  aws pricing get-products --region us-east-1 --service-code "$1" --max-items 20 \
    --filters 'Type=TERM_MATCH,Field=regionCode,Value=us-east-1' \
              "Type=TERM_MATCH,Field=usagetype,Value=$2" \
    --output json |
  USAGE="$2" python3 -c '
import json, os, sys
usage = os.environ["USAGE"]
d = json.load(sys.stdin)
for p in d.get("PriceList", []):
    prod = json.loads(p)
    for term in prod["terms"]["OnDemand"].values():
        for dim in term["priceDimensions"].values():
            print("%-42s | %-10s | %-12s | %s" % (
                usage, dim["unit"], dim["pricePerUnit"]["USD"], dim["description"]))
'
}

echo "# NorthStar Lab 7 rate card — us-east-1 — pulled $(date -u +%Y-%m-%dT%H:%MZ)"
echo "# Columns: usage_type | unit | price_usd | description (returned by the API)"
echo

echo "## SageMaker — hosting, processing, batch transform, serverless"
price AmazonSageMaker USE1-Host:ml.t2.medium
price AmazonSageMaker USE1-Host:ml.m5.large
price AmazonSageMaker USE1-Processing:ml.t3.medium
price AmazonSageMaker USE1-Tsform:ml.m5.large
price AmazonSageMaker USE1-ServerlessInf:Mem-2GB
echo

echo "## SageMaker Feature Store"
price AmazonSageMaker USE1-FeatureStore:WriteRequestUnits
price AmazonSageMaker USE1-FeatureStore:ReadRequestUnits
price AmazonSageMaker USE1-FeatureStore:TimedAndPITRStorage
echo

echo "## Glue"
price AWSGlue USE1-ETL-DPU-Hour
price AWSGlue USE1-Crawler-DPU-Hour
price AWSGlue USE1-ETL-Flex-DPU-Hour
echo

echo "## S3 (three storage tiers are returned for the same usage type)"
price AmazonS3 TimedStorage-ByteHrs
price AmazonS3 Requests-Tier1
price AmazonS3 Requests-Tier2
echo

echo "## CloudWatch (four metric tiers; read the description)"
price AmazonCloudWatch CW:AlarmMonitorUsage
price AmazonCloudWatch CW:MetricMonitorUsage
echo

echo "## Bedrock — DeepSeek v3.2 (see the write-up: our agent model is a"
echo "## self-hosted LiteLLM alias, so this is the Bedrock cross-check, not the bill)"
price AmazonBedrock USE1-deepseek.v3.2-input-tokens
price AmazonBedrock USE1-deepseek.v3.2-output-tokens
