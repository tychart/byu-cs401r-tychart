#!/usr/bin/env python3
"""Lab 7 unit-economics model for the NorthStar AI platform.

Every dollar figure in Section 2 of docs/lab7-value-scorecard.md comes from this
script, and this script writes docs/lab7-cost-model.csv. Run it to reproduce:

    uv run python scripts/lab7_cost_model.py

Design rules (they are the point of the exercise):

*   Dollars are `usage x published rate`. Never from the invoice. The invoice for
    our own November was $0.64 of NorthStar usage because the free tier absorbs
    almost all of it, and it would teach nothing about production scale.
*   Usage quantities are measured, from this account, and the command that
    produced each is named in `source`.
*   Rows are rounded to cents and the total is the SUM OF THE ROUNDED ROWS, so
    the CSV reconciles to the stated total to the cent.
"""

import csv
import pathlib

# --- measured inputs -------------------------------------------------------
# Lab dataset (docs/lab2-data-contract.md, verified 2026-10-16):
LAB_TX = 157_627          # transaction rows in processed/customers
LAB_CUSTOMERS = 9_999     # distinct customer_id
LAB_MONTHS = 15           # purchase_date range 2025-04-01 .. 2026-06-30

# Glue job runs (aws glue get-job-runs ..., 2026-12-02):
TRANSFORM_DPU_S = 252.0   # 2 DPU x 126 s  (jr_3e6ad485...)
FEATURE_DPU_S = 432.0     # 2 DPU x 216 s  (jr_09726a57..., SUCCEEDED)
FAILED_DPU_S = 242.0      # 2 DPU x 121 s  (jr_4bf3f64b..., FAILED - failures bill)

# Crawler (Cost Explorer Oct 2026, USE1-Crawler-DPU-Hour = 0.161945
# for ONE crawl whose measured runtime was 70.79 s -> the 10-minute minimum bill).
CRAWLER_DPU_H = 0.161945

# Agent (docs/lab3-evidence/agent-cost.csv, final eval runs, n=12):
AGENT_IN_TOKENS = 5_511.0
AGENT_OUT_TOKENS = 544.0
AGENT_RUNTIME_PER_SESSION = 0.0033   # measured per-session AgentCore runtime
TOK_IN_PER_M = 0.14                  # LiteLLM proxy price for deepseek-flash
TOK_OUT_PER_M = 0.28

# --- rate card (scripts/pull-lab7-rate-card.sh, 2026-12-02) -----------------
R_T2_MEDIUM_HOUR = 0.056
R_M5_LARGE_HOUR = 0.115
R_GLUE_DPU_HOUR = 0.44
R_FS_READ_PER_M = 0.25
R_FS_STORAGE_GB_MO = 0.45
R_S3_GB_MO = 0.023
R_ALARM_MO = 0.10
R_METRIC_MO = 0.30

# --- case figures (Lab 7 handout, section "Two case numbers") --------------
PROD_CUSTOMERS = 2_100_000
SCORING_RUNS_PER_MONTH = 30        # Lab 7 task 2b: "2.1M active customers scored daily"
DAILY_CONTACTS = 14_000            # case, docs/lab1-adr.md
DAYS_PER_MONTH = 30
AGENT_IN_SCOPE = 0.60              # assumption: share of contacts the agent can resolve
AGENT_AUTOMATION_TARGET = 0.50     # case target
OFFERS_PER_MONTH = 210_000         # top decile of 2.1M, one offer/customer/month

LABOUR_RATE = 80.0
LABOUR_HOURS = 80.0                # 0.5 FTE across data/ML/platform/agent

# --- derived scale ---------------------------------------------------------
PREDICTIONS_MONTH = PROD_CUSTOMERS * SCORING_RUNS_PER_MONTH
TX_PER_CUSTOMER_YEAR = LAB_TX / LAB_CUSTOMERS * 12 / LAB_MONTHS
SCALE = PROD_CUSTOMERS / LAB_CUSTOMERS
PROD_TX_YEAR = PROD_CUSTOMERS * TX_PER_CUSTOMER_YEAR
PROD_TX_MONTH = PROD_TX_YEAR / 12

rows = []


def add(line_item, category, usage, unit, rate, cost, source, assumption):
    rows.append(dict(line_item=line_item, category=category, usage_quantity=usage,
                     unit=unit, rate_usd=rate, monthly_cost_usd=round(cost, 2),
                     source=source, assumption=assumption))


# 1. Compute (training) -----------------------------------------------------
add("Model training + CI (churn, monthly retrain)", "Compute (training)",
    1, "retrain-month", 0.03, 0.03,
    "Lab 4 measured: CodeBuild ~4 min @ $0.005/min + ml.m5.large spot 55 s @ $0.115/hr",
    "1 retrain/month; training runs on a laptop, so the AWS bill is CI + spot only. "
    "The engineer time is in the human-labor row, not free.")

# 2. Compute (inference) ----------------------------------------------------
add("Churn endpoint, 2 x ml.t2.medium, 24/7", "Compute (inference)",
    1460, "instance-hours", R_T2_MEDIUM_HOUR, 1460 * R_T2_MEDIUM_HOUR,
    "Price list 2026-12-02: USE1-Host:ml.t2.medium $0.056/hr",
    "2 instances x 730 hr, as architected in Labs 5-6 (canary: 1 champion + 1 canary)")

sessions = DAILY_CONTACTS * DAYS_PER_MONTH * AGENT_IN_SCOPE * AGENT_AUTOMATION_TARGET
add("AgentCore session runtime", "Compute (inference)",
    sessions, "sessions", AGENT_RUNTIME_PER_SESSION,
    sessions * AGENT_RUNTIME_PER_SESSION,
    "Lab 3 measured: $0.0033/session at the 60 s idle timeout (agent-cost.csv)",
    "14,000 contacts/day (case) x 30 days x 60% in-scope x 50% automation target "
    "(both the 60% and the target are assumptions, not measurements)")

# 3. Data pipeline, storage, transfer --------------------------------------
pass_dpu_s = TRANSFORM_DPU_S + FEATURE_DPU_S
prod_pass_dpu_h = pass_dpu_s * SCALE / 3600
add("Glue ETL full-history rebuild (daily)", "Data pipeline, storage and transfer",
    round(prod_pass_dpu_h * SCORING_RUNS_PER_MONTH, 2), "DPU-hours", R_GLUE_DPU_HOUR,
    prod_pass_dpu_h * SCORING_RUNS_PER_MONTH * R_GLUE_DPU_HOUR,
    "Glue job runs: 252 + 432 DPUSeconds on 157,627 rows; CE Oct USE1-ETL-DPU-Hour $0.44",
    f"linear scale x{SCALE:.1f} (2.1M customers / 9,999); 30 passes/month. "
    "Linear extrapolation of a job with large fixed startup overhead is an UPPER bound")

add("Glue crawler (daily, 10-min billing minimum)", "Data pipeline, storage and transfer",
    round(CRAWLER_DPU_H * SCORING_RUNS_PER_MONTH, 2), "DPU-hours", R_GLUE_DPU_HOUR,
    CRAWLER_DPU_H * SCORING_RUNS_PER_MONTH * R_GLUE_DPU_HOUR,
    "CE Oct 2026: USE1-Crawler-DPU-Hour = 0.161945 for one crawl of 70.79 s runtime",
    "held FLAT at lab scale: a 71 s crawl bills the 10-minute minimum, and crawl time "
    "is per-table overhead, not row count")

add("Feature Store online reads (1 per prediction)",
    "Data pipeline, storage and transfer",
    PREDICTIONS_MONTH / 1_000_000, "million reads", R_FS_READ_PER_M,
    PREDICTIONS_MONTH / 1_000_000 * R_FS_READ_PER_M,
    "Price list 2026-12-02: USE1-FeatureStore:ReadRequestUnits $0.25/million",
    "63M predictions/month, one GetRecord per prediction, no caching")

add("Feature Store online storage", "Data pipeline, storage and transfer",
    2.1, "GB-month", R_FS_STORAGE_GB_MO, 2.1 * R_FS_STORAGE_GB_MO,
    "Price list 2026-12-02: USE1-FeatureStore:TimedAndPITRStorage $0.45/GB-month",
    "2.1M customer rows x ~1 KB of 11 numeric features")

add("S3 raw/processed/features/artifacts storage",
    "Data pipeline, storage and transfer",
    round(0.8148 * SCALE, 1), "GB-month", R_S3_GB_MO, 0.8148 * SCALE * R_S3_GB_MO,
    "CE Nov 2026: TimedStorage-ByteHrs = 0.8148 GB-month for the lab bucket",
    f"scale x{SCALE:.1f} on the measured lab footprint; does not model the 24-month "
    "raw retention the case requires")

# 4. Third-party APIs (Bedrock) --------------------------------------------
agent_tokens = sessions * (AGENT_IN_TOKENS * TOK_IN_PER_M +
                           AGENT_OUT_TOKENS * TOK_OUT_PER_M) / 1_000_000
add("Agent model tokens (deepseek-flash via LiteLLM)", "Third-party APIs and services (Bedrock)",
    round(sessions * (AGENT_IN_TOKENS + AGENT_OUT_TOKENS) / 1_000_000, 2),
    "million tokens",
    round(agent_tokens / (sessions * (AGENT_IN_TOKENS + AGENT_OUT_TOKENS) / 1_000_000), 4),
    agent_tokens,
    "Lab 3 measured final eval: 5,511 in / 544 out tokens per session; $0.14/$0.28 per M",
    "blended rate shown because the proxy price differs for input and output; "
    "Bedrock's own DeepSeek v3.2 list price is $0.62/$1.85 per M (4.4x/6.6x higher)")

offer_tokens = OFFERS_PER_MONTH * (1_000 * TOK_IN_PER_M + 300 * TOK_OUT_PER_M) / 1_000_000
add("Offer generation tokens (projected, not deployed)",
    "Third-party APIs and services (Bedrock)",
    OFFERS_PER_MONTH * 1_300 / 1_000_000, "million tokens",
    round(offer_tokens / (OFFERS_PER_MONTH * 1_300 / 1_000_000), 4), offer_tokens,
    "Rate card: $0.14/$0.28 per M (deepseek-flash)",
    "210,000 offers/month (top decile, one/customer/month) x assumed 1,000 in / 300 out")

# 5. Human labour ----------------------------------------------------------
add("Engineering and ops labour", "Human labor", LABOUR_HOURS, "hours",
    LABOUR_RATE, LABOUR_HOURS * LABOUR_RATE,
    "Task assumption: $80/hr",
    "0.5 FTE: data pipeline, model maintenance, platform/on-call, agent+offer tuning")

# 6. Platform and tooling --------------------------------------------------
add("CloudWatch alarms (8)", "Platform and tooling", 8, "alarm-months", R_ALARM_MO,
    8 * R_ALARM_MO, "Price list 2026-12-02: CW:AlarmMonitorUsage $0.10/alarm-month",
    "8 northstar* alarms as built in Lab 6; the free tier (10) covers lab scale only")

add("CloudWatch custom metrics (12)", "Platform and tooling", 12, "metric-months",
    R_METRIC_MO, 12 * R_METRIC_MO,
    "Price list 2026-12-02: CW:MetricMonitorUsage $0.30 for the first 10,000",
    "first-tier rate, read from the description field; the API also returns $0.10/$0.05/$0.02")

add("MLflow App (serverless, no additional charge)", "Platform and tooling", 1,
    "platform-month", 0.0, 0.0,
    "Lab 3-4: MLflow App bills no serverless charge (unlike a Tracking Server, $0.60/hr)",
    "kept running permanently; the alternative architecture costs ~$438/month")

# --- write the CSV --------------------------------------------------------
out = pathlib.Path("docs/lab7-cost-model.csv")
with out.open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=[
        "line_item", "category", "usage_quantity", "unit", "rate_usd",
        "monthly_cost_usd", "source", "assumption"])
    w.writeheader()
    w.writerows(rows)

# --- report ---------------------------------------------------------------
categories = [
    "Compute (training)",
    "Compute (inference)",
    "Data pipeline, storage and transfer",
    "Third-party APIs and services (Bedrock)",
    "Human labor",
    "Platform and tooling",
]
print(f"scale factor             : x{SCALE:.2f}  "
      f"(2.1M / {LAB_CUSTOMERS:,} customers)")
print(f"transactions/customer/yr : {TX_PER_CUSTOMER_YEAR:.2f}")
print(f"production tx/month      : {PROD_TX_MONTH:,.0f}")
print(f"predictions/month        : {PREDICTIONS_MONTH:,}")
print(f"agent sessions/month     : {sessions:,.0f}")
print()
print(f"{'line item':52s} {'usage':>12s} {'unit':14s} {'$/mo':>9s}")
print("-" * 92)
for r in rows:
    print(f"{r['line_item'][:52]:52s} {r['usage_quantity']:>12,.2f} "
          f"{r['unit'][:14]:14s} {r['monthly_cost_usd']:>9,.2f}")

print()
totals = {c: round(sum(r["monthly_cost_usd"] for r in rows if r["category"] == c), 2)
          for c in categories}
for c in categories:
    print(f"{c:45s} ${totals[c]:>10,.2f}")
total = round(sum(totals.values()), 2)
print(f"{'TOTAL':45s} ${total:>10,.2f}")
print(f"{'vs $85,000/month budget':45s} {100 * total / 85000:>10.2f}%")
print(f"{'AWS-only subtotal':45s} "
      f"${total - totals['Human labor']:>10,.2f}")

# --- per-1,000-prediction arithmetic -------------------------------------
print()
print("Cost per 1,000 churn predictions")
print("-" * 92)
comps = {
    "Inference (2 x ml.t2.medium 24/7)": 1460 * R_T2_MEDIUM_HOUR,
    "Amortized training": 0.03,
    "Feature Store online reads": PREDICTIONS_MONTH / 1_000_000 * R_FS_READ_PER_M,
    "Data pipeline allocated to churn":
        prod_pass_dpu_h * SCORING_RUNS_PER_MONTH * R_GLUE_DPU_HOUR
        + CRAWLER_DPU_H * SCORING_RUNS_PER_MONTH * R_GLUE_DPU_HOUR,
}
for k, v in comps.items():
    print(f"  {k:45s} ${v:>9,.2f}/mo  ${1000 * v / PREDICTIONS_MONTH:.6f}/1k")
per_1k = sum(comps.values()) * 1000 / PREDICTIONS_MONTH
print(f"  {'TOTAL':45s} ${sum(comps.values()):>9,.2f}/mo  ${per_1k:.4f}/1k")

# weekly-scoring sensitivity (the case ADR says weekly Monday 6 AM)
weekly = PROD_CUSTOMERS * 4.333
per_1k_weekly = (1460 * R_T2_MEDIUM_HOUR
                 + 0.03
                 + weekly / 1_000_000 * R_FS_READ_PER_M
                 + prod_pass_dpu_h * 4.333 * R_GLUE_DPU_HOUR
                 + CRAWLER_DPU_H * 4.333 * R_GLUE_DPU_HOUR) * 1000 / weekly
print(f"\n  weekly-scoring sensitivity ({weekly/1e6:.1f}M predictions/mo): "
      f"${per_1k_weekly:.4f}/1k")

# pipeline fixed-overhead sensitivity: the handout's four runs of the same pass
# on identical data were 380/400/430/502 DPU-s (32% spread with no input change),
# so Glue's DPU-seconds for one logical job is a band, not a constant.
print("\n  pipeline linearity check: our 157,627-row pass is 684 DPU-s. The handout's "
      "four runs of the same pass on identical data were 380/400/430/502 DPU-s, a "
      "32% spread with no input change. Removing ~60 s of fixed startup per job gives")
ovh = ((TRANSFORM_DPU_S - 120) + (FEATURE_DPU_S - 120)) * SCALE / 3600
print(f"  {ovh:.1f} DPU-h/pass instead of {prod_pass_dpu_h:.1f} "
      f"-> pipeline ${ovh*30*R_GLUE_DPU_HOUR:,.2f}/mo instead of "
      f"${prod_pass_dpu_h*30*R_GLUE_DPU_HOUR:,.2f}/mo")
