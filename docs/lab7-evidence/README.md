# Lab 7 evidence

| File | What it is | How it was produced |
| --- | --- | --- |
| `ce-oct-2026-service.json` | October 2026 Cost Explorer, grouped by SERVICE | `aws ce get-cost-and-usage --time-period Start=2026-10-01,End=2026-11-01 --granularity MONTHLY --metrics UsageQuantity --group-by Type=DIMENSION,Key=SERVICE` |
| `ce-oct-2026-service-usage.json` | October 2026 usage quantities by `USAGE_TYPE` — the source of the measured Glue crawler DPU-hours (0.161945) and Feature Store write units used in the cost model | same command, `Key=USAGE_TYPE` |
| `ce-nov-2026-service.json` | November 2026, by SERVICE | as above for November |
| `ce-nov-2026-service-usage.json` | November 2026, by `USAGE_TYPE` | as above |
| `ce-nov-2026-usage-and-cost.json` | November 2026, `UsageQuantity` **and** `UnblendedCost` by usage type — the cross-check that shows CloudWatch alarms and custom metrics billed $0.0000 while the platform was running | `--metrics UsageQuantity UnblendedCost` (the only calls that cost money: $0.01 each) |

The rate card itself is not stored here: `scripts/pull-lab7-rate-card.sh` writes
`docs/lab7-rate-card.txt` (free, reproducible, dated).

Why `UnblendedCost` is in the file at all: it is the evidence for the lab's
central claim. November's NorthStar usage billed **$0.638** and the free tier
absorbed the alarms, the metrics and the Feature Store storage. Dollars come
from the rate card and usage quantities, never from the invoice.
