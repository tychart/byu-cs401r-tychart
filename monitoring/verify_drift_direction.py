#!/usr/bin/env python3
"""Prove the drift analysis actually detects drift (Lab 6 Task 1 sanity check).

WHY THIS EXISTS
---------------
The graded drift run reported `violation_count = 0`. That is a PASS, but on its
own it does not distinguish "the detector ran and found nothing" from "the
detector is wired wrong and can never fire" -- the failure mode the handout calls
the most dangerous defect in the lab (KS p-values move opposite to PSI).

This script runs the SAME code path as `evidently_drift.main()` twice:

  1. CLEAN   : 589 rows drawn from the baseline  -> expect 0 violations
  2. SHIFTED : the same rows, mean-shifted hard  -> expect violations

If both expectations hold, the module is proven to be a working detector, not a
constant "no drift" report. It needs no AWS account and costs nothing.

RUNNING IT
----------
The repo venv pins pandas 3.x, which Evidently 0.7.21 does not support. Run this
in the same environment the processing container builds, e.g.:

    uv venv /tmp/ev-verify --python 3.12
    uv pip install --python /tmp/ev-verify/bin/python 'evidently==0.7.21' 'pandas<3'
    /tmp/ev-verify/bin/python monitoring/verify_drift_direction.py

Exit code 0 = detector behaves correctly; 1 = it does not.
"""

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evidently_drift as ed  # noqa: E402

from evidently import Dataset, DataDefinition, Report  # noqa: E402
from evidently.metrics import ValueDrift, DriftedColumnsCount  # noqa: E402

BASELINE = "monitoring/baseline/baseline.csv"
N = 589


def analyse(baseline: pd.DataFrame, current: pd.DataFrame, label: str) -> int:
    """Mirror evidently_drift.main(): same DataDefinition, metrics, reduction."""
    dd = DataDefinition(numerical_columns=ed.FEATURE_COLUMNS)
    ref = Dataset.from_pandas(baseline, data_definition=dd)
    cur = Dataset.from_pandas(current, data_definition=dd)
    metrics = [ValueDrift(column=c, method=m, threshold=t)
               for c, (m, t) in ed.DRIFT_PLAN.items()]
    metrics.append(DriftedColumnsCount(drift_share=0.3))
    full = json.loads(Report(metrics).run(cur, ref).json())

    print(f"\n== {label}")
    print(f"{'feature':<28} {'test':<5} {'value':>12} {'thresh':>8}  drift")
    print("-" * 68)
    violations = 0
    for m in full["metrics"]:
        col = m.get("config", {}).get("column")
        if not col or col not in ed.DRIFT_PLAN:
            continue
        method, threshold = ed.DRIFT_PLAN[col]
        value = float(m["value"])
        drifted = ed.drift_direction(method, value, threshold)
        violations += drifted
        print(f"{col:<28} {method:<5} {value:>12.4f} {threshold:>8} "
              f"{'  YES' if drifted else '   no'}")
    print(f"violation_count = {violations}")
    return violations


def main() -> int:
    baseline = pd.read_csv(BASELINE)
    clean = baseline.sample(N, random_state=7).reset_index(drop=True)

    shifted = clean.copy()
    for c in ("days_since_last_purchase", "purchase_frequency_30d", "avg_order_value"):
        shifted[c] = shifted[c] * 0.3 + 500            # PSI rises with drift
    for c in ("category_diversity_score", "total_spend_90d"):
        shifted[c] = shifted[c] + 10 * shifted[c].std() + 5   # KS p-value falls

    v_clean = analyse(baseline.head(5000), clean, "CLEAN (baseline subsample) - expect 0")
    v_shifted = analyse(baseline.head(5000), shifted, "SHIFTED (synthetic drift) - expect > 0")

    ok = v_clean == 0 and v_shifted > 0
    print("\n" + ("PASS - detector fires on drift and stays quiet on clean data"
                  if ok else "FAIL - analysis does not distinguish clean from drifted"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
