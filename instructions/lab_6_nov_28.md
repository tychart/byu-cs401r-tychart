 Lab 6: Monitoring & Reliability body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif; line-height:1.55;max-width:52rem;margin:2rem auto;padding:0 1.25rem;color:#1a1a1a} code{background:#f4f4f4;padding:.12em .35em;border-radius:3px;font-size:.92em} pre{background:#f4f4f4;padding:1rem;border-radius:5px;overflow-x:auto} pre code{background:none;padding:0} table{border-collapse:collapse;width:100%;margin:1rem 0} th,td{border:1px solid #ccc;padding:.5rem .6rem;text-align:left;vertical-align:top} th{background:#f0f0f0} blockquote{border-left:4px solid #c8102e;margin:1rem 0;padding:.4rem 1rem;background:#fafafa} h1,h2,h3{line-height:1.25} hr{border:none;border-top:1px solid #ddd;margin:2rem 0}

Lab 6: Monitoring & Reliability
===============================

**Assigned:** Thu Nov 12 | **Due:** Sat Nov 28, midnight **Chapters:** _Metrics, Benchmarks & Guardrails_, _Monitoring & Observability_, _Reliability Engineering_ **Builds on:** Labs 1–5 — instruments the production system deployed in Lab 5

Objective
---------

A deployed model with no monitoring is a liability. This lab instruments the NorthStar platform end-to-end: five monitoring layers, a full alert architecture, SLOs with error budgets, and operational runbooks for failure scenarios. After this lab, your platform can fail gracefully and recover fast.

Starter Kit
-----------

Download **Lab6 Starter Kit** from the Week 11 module, or copy the files from https://github.com/byu-cs401r4-f26/cs401r-lab6-template. Unzip it at the root of your `cs401r-<your-netid>` repo; every file lands at the path this handout uses.

*   `scripts/preflight-lab6.sh`: checks data capture, the execution role, and processing quota before you spend anything. Run it first.
*   `scripts/teardown-lab6.sh`: stops in-flight processing jobs, then deletes the endpoint and everything else Lab 6 bills for. Writes `docs/lab6-teardown-output.txt`.
*   `monitoring/run_evidently_job.py`: the launcher. Uploads the analysis script, checks that captured data exists, and runs the processing job.
*   `monitoring/evidently_drift.py`: the analysis that runs inside the job. **`drift_direction()` is a stub you implement**, and `DRIFT_PLAN` is a starting point you change to match your Task 2 plan. The launcher refuses to start a job until the stub is gone.
*   `deployment/configs/canary_deploy_realtime.py`: rolls a new endpoint config with data capture on (Prerequisite 1). Reads the `deployment/configs/sample.csv` you created in Lab 5.

You write the CloudWatch metric publisher yourself (Task 1), and you add one IAM role, `ModelMonitorExecution`, from the Terraform in Prerequisite 2. Everything else comes from Labs 1–5: the other IAM roles from Lab 2 and the endpoint from Lab 5.

> **Added Wed Nov 18, 2026.** The handout always ran these scripts, but no starter kit shipped them. If you started earlier, copy them into your repo now. The due date is unchanged.
> 
> **Updated Wed Nov 18, 2026, evening.** If you downloaded the kit before this update, download it again. Changes from a full reference run on AWS: `run_evidently_job.py` uploads the analysis script under `monitoring/` (the only prefix the execution role can read); `evidently_drift.py` drops duplicate test payloads (trap 13); `teardown-lab6.sh` no longer reports a clean region as live; and the kit no longer contains `deployment/configs/sample.csv`, which overwrote your Lab 5 file. If yours was overwritten, restore it with `git checkout lab5-submit -- deployment/configs/sample.csv`. Prerequisites 2 and 3 are new.
> 
> **Added Thu Nov 19, 2026.** _Submitting Lab 6_ now lists every task, every file the TA grades, and what each file must show, with a capture block for the evidence that only exists while the endpoint is live. No criteria or points changed. Read it before you deploy.

* * *

Getting Your Repository
-----------------------

Keep working in the repository you created for Lab 1, `cs401r-<your-netid>`. This lab extends the platform you already built; **do not start a new repository.**

* * *

Submitting Lab 6
----------------

Read this section before you deploy anything. Half of the Task 1 evidence (the metrics behind each dashboard layer, the drift jobs, the alarm states) can only be captured **while the endpoint is live**, and the lab requires you to delete the endpoint before you submit. Once it is gone, that evidence cannot be recreated without deploying again and paying for it again.

### What you submit in Canvas

1.  Commit everything in the table below to `main`.
2.  Tag that commit and push the tag:

`bash git tag lab6-submit git push origin main lab6-submit`

3.  Submit **your repository URL** in Canvas. Do not submit the tag name. It is always `lab6-submit` for this lab, and the TA looks for it.

The TA grades `git checkout lab6-submit`, so anything you push afterwards while starting the next lab does not change this lab's grade. **If you forget the tag, you are graded at your last commit before the Canvas deadline** — which, if you have already started the next lab, may not be the work you meant to submit. Tag it.

**The TA grades your repository, never your AWS account.** By the deadline your endpoint must be deleted, so nothing in AWS is left to inspect. If the evidence is not committed, the TA treats the task as not done. **CLI output is the evidence.** Screenshots are optional. The console lags the live API by hours, so a screenshot proves nothing the CLI output does not.

### The tasks at a glance

Task

Points

What you do

Where it lands

Prerequisites

—

Add the `ModelMonitorExecution` role and the two `PutMetricData` grants; roll a data-capture endpoint

`infrastructure/modules/iam/`

1 — Five-layer monitoring

35

Baseline, Evidently drift job, metric publisher, `NorthStar-AI-Platform` dashboard

`monitoring/`, `docs/lab6-monitoring-output.txt`

2 — Drift detection plan

15

Drift types, a test and threshold per feature, a concept-drift proxy with its lag

`docs/lab6-runbook.md`

3 — Alert architecture

15

≥ 6 tiered alerts, escalation per tier, ≥ 1 suppression rule

`monitoring/alerts/`

4 — SLO design

15

Four SLOs with numeric error budgets and freeze triggers

`docs/lab6-runbook.md`

5 — Runbooks

20

Two runbooks in the required structure

`docs/lab6-runbook.md`

Teardown

gate

`scripts/teardown-lab6.sh`, every region clean

`docs/lab6-teardown-output.txt`

Tasks 2–5 are 65 of the 100 points and need no AWS at all. Do not leave them for the last evening.

### The complete list

File names under `docs/` are exact. Other paths are the ones the commands below and the starter kit use; keep them and the commands work as written.

File

Task

What it must show

`docs/lab6-monitoring-output.txt`

1

Sections 1–12 from the capture block below: endpoint with capture on, captured objects per variant, the baseline in S3, your drift jobs, a datapoint for each of the five layers, the alarms and their states, the dashboard, and the post-teardown check

`monitoring/baseline/baseline.csv`

1

A header row plus your Lab 2 training customers, **exactly the 11 features the endpoint receives**, in `FEATURE_COLUMNS` order. No `churn_label`, no `churn_risk_score`

`monitoring/evidently_drift.py`

1, 2

`drift_direction()` implemented so PSI drifts on `value > threshold` and KS drifts on `value < threshold`. `DRIFT_PLAN` matches the per-feature table in your Task 2 plan

`monitoring/reports/drift_report.json` and `drift_violations.json`

1

Downloaded from `s3://<bucket>/monitoring/reports/<job>/` after a `Completed` job. `captured_records` ≥ 500, `underpowered_window: false`. Zero violations is a pass. Fabricated drift is not

`monitoring/publish_metrics.py`

1

Your publisher: reads `drift_violations.json` and calls `put_metric_data` from your laptop for the model layer and the business-layer metric

`monitoring/dashboards/northstar-dashboard.json`

1

Valid CloudWatch dashboard JSON, exported from the live `NorthStar-AI-Platform` dashboard, at least one widget bound to a real metric per layer

`monitoring/alerts/`

3

Alarm Terraform and/or a spec document: ≥ 6 alerts with P1–P4 tiers, an escalation action per tier, ≥ 1 suppression rule. Every `ModelLatency` threshold in **microseconds**

`docs/lab6-runbook.md`

2, 4, 5

The drift plan (three required parts), the four-row SLO table with error budgets and freeze triggers, and two runbooks with all six sections filled

`infrastructure/modules/iam/main.tf` and `outputs.tf`

prereq

The `ModelMonitorExecution` role and policy, and the `PutMetricData` statements for MLEngineer and DataEngineer. Not graded on its own, but the drift job cannot run without them

`docs/lab6-teardown-output.txt`

gate

Written by `scripts/teardown-lab6.sh`. Ends with `TEARDOWN COMPLETE` and every region `clean`

`docs/lab6-mlflow-runs.txt`

1

Optional. `mlflow.search_runs` output for the `northstar-drift` experiment. No rubric line, but it is the record Lab 7 builds on

**Do not commit Terraform state from `monitoring/alerts/`.** Running `terraform apply` there writes `terraform.tfstate` next to your `.tf` file. The provided `.gitignore` excludes `*.tfstate`. Check `git status` before you add the directory.

### How to capture the evidence: two windows

You capture evidence twice: once with everything live, and once after teardown. Run every block from the repo root.

**Helpers.** Paste these into each new terminal first. The start time is computed in Python so the same line works on macOS and Linux. Change `NS` and the metric names in sections 5 and 6 if your publisher writes different ones.

    OUT=docs/lab6-monitoring-output.txt
    EP=northstar-churn-prod
    ACCT=$(aws sts get-caller-identity --query Account --output text)
    B=northstar-dev-data-$ACCT
    NS=NorthStar/ChurnModel
    S=$(python3 -c 'import datetime as d; print((d.datetime.now(d.timezone.utc)-d.timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%SZ"))')
    E=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    cap () { echo; echo "===== $1  ($(date -u +%Y-%m-%dT%H:%M:%SZ)) ====="; }
    

**Window 1: everything live.** Run it after your drift job has completed, your publisher has run, your alarms exist and your dashboard is saved, and **before** you tear down. This block creates the file. Window 2 appends to it.

    {
      echo "Lab 6 monitoring evidence - account $ACCT"
      cap "1. Endpoint, variants, data capture"
      aws sagemaker describe-endpoint --endpoint-name $EP \
        --query '{Status:EndpointStatus,Config:EndpointConfigName,Variants:ProductionVariants[].{Name:VariantName,Weight:CurrentWeight},Capture:DataCaptureConfig}'
      cap "2. Captured objects per variant"
      for v in champion canary; do
        echo "$v: $(aws s3 ls s3://$B/datacapture/$EP/$v/ --recursive | wc -l | tr -d ' ') files"
      done
      cap "3. Baseline in S3"
      aws s3 ls s3://$B/monitoring/baseline/
      cap "4. Drift jobs"
      for j in $(aws sagemaker list-processing-jobs --name-contains nsc-evidently \
                   --query 'ProcessingJobSummaries[].ProcessingJobName' --output text); do
        aws sagemaker describe-processing-job --processing-job-name $j \
          --query '{Job:ProcessingJobName,Status:ProcessingJobStatus,Role:RoleArn,Instance:ProcessingResources.ClusterConfig.InstanceType,Start:ProcessingStartTime,End:ProcessingEndTime}'
      done
      cap "5. Business layer: custom metric"
      aws cloudwatch get-metric-statistics --namespace $NS --metric-name ChurnAlertVolume \
        --dimensions Name=EndpointName,Value=$EP \
        --start-time $S --end-time $E --period 3600 --statistics Maximum
      cap "6. Model layer: drift metric"
      aws cloudwatch get-metric-statistics --namespace $NS --metric-name DriftDetected \
        --dimensions Name=EndpointName,Value=$EP \
        --start-time $S --end-time $E --period 300 --statistics Maximum \
        --query 'Datapoints[].[Timestamp,Maximum]' --output text
      cap "7. Pipeline layer: recent Glue job runs"
      for j in northstar-dev-transform northstar-dev-feature-engineer; do
        aws glue get-job-runs --job-name $j \
          --query 'JobRuns[:3].[JobName,StartedOn,JobRunState,ExecutionTime]' --output text
      done
      cap "8. Application layer: ModelLatency p50/p95/p99 on champion (MICROSECONDS)"
      aws cloudwatch get-metric-statistics --namespace AWS/SageMaker --metric-name ModelLatency \
        --dimensions Name=EndpointName,Value=$EP Name=VariantName,Value=champion \
        --start-time $S --end-time $E --period 3600 --extended-statistics p50 p95 p99 \
        --query 'Datapoints[].[Timestamp,ExtendedStatistics.p50,ExtendedStatistics.p95,ExtendedStatistics.p99]' --output text
      cap "9. Infrastructure layer: CPU and memory on champion (last 30 min, 5-min averages)"
      for m in CPUUtilization MemoryUtilization; do
        echo "-- $m"
        aws cloudwatch get-metric-statistics --namespace /aws/sagemaker/Endpoints --metric-name $m \
          --dimensions Name=EndpointName,Value=$EP Name=VariantName,Value=champion \
          --start-time $S --end-time $E --period 300 --statistics Average \
          --query 'sort_by(Datapoints,&Timestamp)[-6:].[Timestamp,Average]' --output text
      done
      cap "10. Alarms: threshold and state"
      aws cloudwatch describe-alarms \
        --query 'MetricAlarms[?contains(AlarmName,`northstar`)].[AlarmName,MetricName,Threshold,StateValue]' --output text
      cap "11. Dashboard"
      aws cloudwatch list-dashboards --dashboard-name-prefix NorthStar-AI-Platform \
        --query 'DashboardEntries[].[DashboardName,LastModified]' --output text
    } 2>&1 | tee "$OUT"
    

Name every alarm with `northstar` in it. Section 10 and `scripts/teardown-lab6.sh` both find alarms by that string; an alarm without it is invisible to both and keeps billing.

Sections 5–9 pass dimensions as separate arguments on purpose. On macOS the default shell is zsh, which does not split `--dimensions $D` into two arguments the way bash does, and the call fails with a parse error. Percentiles need `--extended-statistics`; asking `--statistics` for `p95` returns nothing, and an empty result looks exactly like missing data.

**Window 2: after teardown.** Run `bash scripts/teardown-lab6.sh`. It writes `docs/lab6-teardown-output.txt`. Then:

    {
      cap "12. After teardown: live API"
      echo "endpoints:               $(aws sagemaker list-endpoints --query 'Endpoints[].EndpointName' --output text | wc -w | tr -d ' ')"
      echo "running processing jobs: $(aws sagemaker list-processing-jobs --status-equals InProgress --query 'ProcessingJobSummaries[].ProcessingJobName' --output text | wc -w | tr -d ' ')"
      echo "northstar alarms:        $(aws cloudwatch describe-alarms --query 'MetricAlarms[?contains(AlarmName,`northstar`)].AlarmName' --output text | wc -w | tr -d ' ')"
    } 2>&1 | tee -a "$OUT"
    

All three must read `0`. The block counts names rather than asking the CLI for `length(...)`: the CLI applies `--query` to each page of results separately, so `length()` on a paginated list prints one number per page, `0` twice, and looks broken.

### Before you tag

Open `docs/lab6-monitoring-output.txt` and read it. An `AccessDenied` line, or a section header with nothing under it, means that section captured nothing. Sections 7 and 9 empty usually mean Prerequisite 3 is missing, not that the system is idle (trap 15). Re-run while the endpoint is still up, not after. Then:

    grep -c '^===== ' docs/lab6-monitoring-output.txt          # 12
    head -1 monitoring/baseline/baseline.csv | tr ',' '\n' | wc -l   # 11
    grep -c 'raise NotImplementedError' monitoring/evidently_drift.py   # 0
    python3 -c "import json; d=json.load(open('monitoring/reports/drift_violations.json')); print(d['captured_records'], d['underpowered_window'], d['violation_count'])"
    python3 -c "import json; print(len(json.load(open('monitoring/dashboards/northstar-dashboard.json'))['widgets']), 'widgets')"
    grep -rn --include='*.tf' -E '(metric_name|threshold) *=' monitoring/alerts/   # each ModelLatency: 200000 / 500000, not 200 / 500
    grep 'TEARDOWN COMPLETE' docs/lab6-teardown-output.txt
    bash scripts/check-secrets.sh                               # CLEAN
    git status --short monitoring/alerts/                       # no terraform.tfstate
    git add docs/ monitoring/ infrastructure/modules/iam/
    git commit -m "Lab 6: monitoring, alerts, SLOs, runbooks, evidence"
    git tag lab6-submit && git push origin main lab6-submit
    

> **Public repositories, deliberately.** You may read how other students approached the problem. Copying their work is plagiarism and is handled under the BYU Honor Code — commit your own. And because these are public: never commit credentials. No `.env`, no `terraform.tfvars`, no AWS keys. Committed secrets are an automatic zero. The provided `.gitignore` already excludes them; do not remove those lines.

* * *

Read This First — Cost
----------------------

**Lab 6 is the most expensive lab in this course.** Not because any one resource is costly, but because it is the only lab that asks you to leave an hourly-billing resource running while you wait for something to happen.

Lab 5 taught you that a SageMaker endpoint bills from `InService` until deletion. Lab 6 re-creates that endpoint _and_ adds a second billing source. **`canary_deploy_realtime.py` always deploys two variants, `champion` and `canary`, one instance each, and you pay for both instances.** Every endpoint rate below is for the pair.

Resource

Rate

Notes

Endpoint — 2 × `ml.t2.medium`

**$0.112 / hr**

Where Lab 5 starts you

Endpoint — 2 × `ml.m5.large`

**$0.230 / hr**

Only if your Lab 5 quota increase came through

Evidently processing job

**$0.05 / hr**

`ml.t3.medium`, billed per second, only while a job runs

CloudWatch alarm

$0.10 / alarm-month

Prorated hourly; 8 alarms ≈ $0.001/hr while they exist

CloudWatch custom metric

$0.30 / metric-month

Prorated hourly, and charged only for hours in which you send data. Each unique name + dimension combination is a separate metric

CloudWatch dashboard

free (first 3)

Then $3/mo

Lab 2 stack (NAT gateway)

~$0.045 / hr

Not new in Lab 6, but the bucket and the Glue jobs must be up, so it bills while you work

The drift job is the cheapest thing in this lab. **Measured 2026-08-07 on `ml.t3.medium`: 10,000 baseline rows against 800 captured records ran in 1 min 59 s of billed instance time and cost about $0.0017.** Round it to a fifth of a cent per run. Run it ten times while you get the inputs right and you have spent two cents. The custom metrics are close to free as well: a publisher that writes 13 metrics during a 3-hour session costs about two cents.

Your bill in this lab is essentially the endpoint, and only the endpoint.

What the endpoint costs you, with one drift run per hour and eight alarms — the column that applies depends on which instance Lab 5 left you on:

If you…

On 2 × `ml.t2.medium`

On 2 × `ml.m5.large`

Work in one focused session and tear down (3 h)

**$0.34**

**$0.70**

Leave it running overnight (14 h)

**$1.61**

**$3.26**

Forget for three days (72 h)

**$8.27**

**$16.76**

Forget for a week (168 h)

**$19.29**

**$39.11**

Burn rate with the endpoint live: **$0.115/hr** on `t2.medium`, **$0.233/hr** on `m5.large`. Add the Lab 2 NAT gateway if that stack is up.

> **A single forgotten Lab 6 endpoint breaches the entire course account's $10/month budget alarm in about 87 hours (3.6 days) on `t2.medium`, or 43 hours (under 2 days) on `m5.large`.** A long weekend is enough. Do the lab in one sitting and tear it down.
> 
> **Corrected Sat Nov 21, 2026.** Earlier versions of this table priced one instance instead of the two the deploy script creates, so every endpoint figure was about half the real cost. They also said custom metrics are not prorated; AWS prorates them by the hour.

**Read that table for what it is actually telling you.** Every meaningful number in it is the endpoint. The monitoring — the entire subject of this lab — rounds to nothing. That is the normal shape of production ML economics: _serving_ is the recurring cost, and _observability_ is close to free by comparison. The instinct to skip monitoring to save money is backwards, and this bill is the proof.

If you automate the analysis on a timer (EventBridge, a cron job, a loop), **that timer keeps launching billable jobs whether or not you are still working, and whether or not the endpoint still exists.** `scripts/teardown-lab5.sh` knows nothing about monitoring. **Use `scripts/teardown-lab6.sh`** — it stops in-flight processing jobs before deleting the endpoint.

Why this lab uses Evidently and not SageMaker Model Monitor
-----------------------------------------------------------

SageMaker Model Monitor is the obvious tool for this lab, and you cannot use it. **Monitoring schedules are closed to new AWS accounts:**

    ValidationException: This operation is in maintenance mode and is not
    available to new customers. Existing customers are unaffected.
    

Both `CreateMonitoringSchedule` and `CreateDataQualityJobDefinition` return this. It is not a quota, not a permission, and not something you did wrong — AWS closed the API to accounts that were not already using it. **Every account in this course is new.** No permission fixes it and there is nothing to request.

So this lab uses **[Evidently](https://github.com/evidentlyai/evidently)**, an open-source Python library for drift detection, running inside a SageMaker Processing Job. You keep the managed compute; you drop the managed control plane that was closed to you.

> **Do not confuse this with Amazon CloudWatch Evidently.** That was an unrelated AWS service for feature flags and A/B experiments, it never did model monitoring, and AWS ended support for it on **16 October 2025**. If you find AWS documentation for "Evidently", it is almost certainly about the dead feature-flag service. The library you want is `pip install evidently` and its docs are at `docs.evidentlyai.com`.

This substitution is worth more than it costs. A managed schedule is a checkbox that hides the analysis behind it. Running Evidently yourself means you must decide _what test to run on which feature at what threshold_ — which is exactly what Task 2 asks you to justify, and exactly the judgement the checkbox was making silently on your behalf.

There is also a practical dividend: Model Monitor's analyzer is a Spark container that needs 8 GB. Evidently is pandas. It runs comfortably on the cheapest instance you have quota for.

Prerequisites — do this before Task 1
-------------------------------------

Run the pre-flight check:

    bash scripts/preflight-lab6.sh
    

### 0\. Use `ml.t3.medium` — and understand why you have no other choice

**Your AWS account's processing-job quota is 0 for every non-burstable instance type.** Not low — zero. `ml.m5.large`, `ml.c5.*`, `ml.m4.*`, `ml.r5.*` and every other general-purpose family will reject the job immediately:

    ResourceLimitExceeded: The account-level service limit
    'ml.m5.large for processing job usage' is 0 Instances
    

Of the 126 processing instance types, exactly **three** have a non-zero AWS default, and all three are burstable: `ml.t3.medium` (4), `ml.t3.large` (4), `ml.t3.xlarge` (2). Verified against `get-aws-default-service-quota` on 2026-07-31.

Check your own before you start:

    aws service-quotas get-service-quota --service-code sagemaker \
      --quota-code L-0CE343FE --query 'Quota.Value' --output text   # ml.t3.medium processing
    

**`ml.t3.medium` (4 GB) is enough.** Verified 2026-08-07: a 10,000-row baseline against 800 captured records completed in **1 min 59 s** of billed time. You do not need `ml.t3.large` and you must not file a quota increase for this lab.

> **This is where the tool choice pays for itself.** The same comparison under Model Monitor's Spark analyzer **fails** on `ml.t3.medium` — it exhausts 4 GB, takes **13 min 43 s** to do it, and then blames your data instead of the instance: _"Please use an instance type with more memory, or reduce the size of job data processed on an instance."_ That message sends you off shrinking a dataset that was never the problem. Evidently on the same instance and the same data finishes in under two minutes.
> 
> **Note the inversion from Lab 5.** Lab 5's trap was that _burstable instances cannot be auto-scaling targets_ — you were forced off `ml.t3.*` onto `ml.m5.large`. In Lab 6 the constraint runs exactly the other way: burstable is the only class with any default processing quota at all. Same instance family, opposite conclusion, one lab apart.
> 
> **Endpoint quota, training quota, and processing quota are three completely separate numbers**, and having one tells you nothing about the others. `ml.m5.large` has a _different_ quota for each. The AWS default for all three on-demand families is 0. An endpoint that deployed fine in Lab 5 tells you nothing about whether a processing job will run in Lab 6.

### 1\. Your endpoint must have data capture enabled

Evidently analyzes inference data that the endpoint captured to S3. **No capture means nothing to analyze.** The launcher checks the capture prefix before it starts a billable job and refuses to launch against an empty one — but understand what it is protecting you from.

**Endpoint configs are immutable.** Capture cannot be switched on for a running endpoint. If your endpoint was deployed without it, you must create a new endpoint config and call `update-endpoint` (~3 min 47 s, zero downtime):

    python deployment/configs/canary_deploy_realtime.py \
      --model-package-arn <arn> --role-arn <arn>
    

Capture lands under `s3://<bucket>/datacapture/<endpoint>/<variant>/<yyyy>/<mm>/<dd>/<hh>/`. It is written **asynchronously** and lags several minutes behind your first invocation. Baselining against an empty prefix fails with a confusing schema error, not a helpful "no input" error — so invoke the endpoint, wait, and confirm objects exist before you baseline.

### 2\. Use the ModelMonitorExecution role, not the ModelMonitor role

The platform has two similarly named roles, and they are **not interchangeable**:

Role

What it is

Use for

`northstar-dev-ModelMonitor`

**Observer** identity. Read-only by design: no S3 write, no ECR pull.

Humans and automation that watch the platform

`northstar-dev-ModelMonitorExecution`

**Service execution** identity. Writes reports, pulls the container.

**The Evidently processing job — this lab**

The drift job is a batch job whose entire purpose is to _write_ its findings (`drift_report.json`, `drift_violations.json`) and it cannot start without pulling its container from ECR. Hand it the observer role and the job fails several minutes in as an opaque `ProcessingJobStatus: Failed`.

This distinction — an identity that observes versus an identity that executes — is the design point, not a technicality. Note it in your Task 3 deliverable.

**You have to create `ModelMonitorExecution` yourself.** Lab 2 created only the observer role. Add the block below to the end of `infrastructure/modules/iam/main.tf`, plus the output after it to `infrastructure/modules/iam/outputs.tf`, then `terraform apply` and wait 30 seconds for IAM to propagate. `scripts/preflight-lab6.sh` checks that the role exists and prints the ARN to pass as `--role-arn`.

    # ── ModelMonitorExecution (Lab 6) ────────────────────────────────────────────
    resource "aws_iam_role" "model_monitor_execution" {
      name = "${var.project}-${var.environment}-ModelMonitorExecution"
    
      assume_role_policy = jsonencode({
        Version = "2012-10-17"
        Statement = [{
          Effect    = "Allow"
          Principal = { Service = "sagemaker.amazonaws.com" }
          Action    = "sts:AssumeRole"
        }]
      })
    }
    
    resource "aws_iam_policy" "model_monitor_execution" {
      name        = "${var.project}-${var.environment}-ModelMonitorExecutionPolicy"
      description = "Evidently drift job: pull the sklearn image, read datacapture and monitoring, write monitoring reports"
    
      policy = jsonencode({
        Version = "2012-10-17"
        Statement = [
          {
            Sid    = "ECRPullProcessingImage"
            Effect = "Allow"
            Action = [
              "ecr:GetAuthorizationToken",
              "ecr:BatchCheckLayerAvailability",
              "ecr:GetDownloadUrlForLayer",
              "ecr:BatchGetImage"
            ]
            Resource = "*"
          },
          {
            Sid      = "S3BucketList"
            Effect   = "Allow"
            Action   = ["s3:ListBucket", "s3:GetBucketLocation"]
            Resource = local.bucket_arn
          },
          {
            Sid    = "ReadCaptureBaselineAndCode"
            Effect = "Allow"
            Action = ["s3:GetObject"]
            Resource = [
              "${local.bucket_arn}/datacapture/*",
              "${local.bucket_arn}/monitoring/*"
            ]
          },
          {
            Sid      = "WriteMonitoringReports"
            Effect   = "Allow"
            Action   = ["s3:PutObject", "s3:AbortMultipartUpload"]
            Resource = "${local.bucket_arn}/monitoring/*"
          },
          {
            Sid    = "CloudWatchLogs"
            Effect = "Allow"
            Action = [
              "logs:CreateLogGroup",
              "logs:CreateLogStream",
              "logs:PutLogEvents",
              "logs:DescribeLogStreams"
            ]
            Resource = "arn:aws:logs:*:*:log-group:/aws/sagemaker/*"
          }
        ]
      })
    }
    
    resource "aws_iam_role_policy_attachment" "model_monitor_execution" {
      role       = aws_iam_role.model_monitor_execution.name
      policy_arn = aws_iam_policy.model_monitor_execution.arn
    }
    

    output "model_monitor_execution_role_arn" {
      description = "ARN of the ModelMonitorExecution role - the Evidently processing job runs as this (Lab 6)"
      value       = aws_iam_role.model_monitor_execution.arn
    }
    

Read what the policy leaves out. The role can write only under `monitoring/`, so a drift job can never overwrite the `raw/`, `features/` or `artifacts/` data it is judging. It has no CloudWatch write, because you publish metrics from your laptop. If your Lab 2 module names the bucket ARN something other than `local.bucket_arn`, use your name.

> **Added Wed Nov 18, 2026.** Earlier versions of this handout said this role came from Lab 2. It never did, so the drift job had no role to run as.

### 3\. Let your endpoint and your Glue jobs publish metrics

Two layers of your dashboard come from metrics AWS publishes **as your roles**, and neither Lab 2 role is allowed to. Nothing errors. The endpoint serves and the Glue jobs succeed, and the infrastructure and pipeline widgets stay empty.

*   The endpoint's CPU, memory and disk metrics (`/aws/sagemaker/Endpoints`) are published as the model's execution role, **MLEngineer**.
*   Glue's `--enable-metrics` job metrics (namespace `Glue`) are published as the job role, **DataEngineer**.

Add one statement to each policy in `infrastructure/modules/iam/main.tf`, then `terraform apply`:

          # in the MLEngineer policy's Statement list
          {
            Sid      = "EndpointInstanceMetrics"
            Effect   = "Allow"
            Action   = ["cloudwatch:PutMetricData"]
            Resource = "*"
            Condition = {
              StringEquals = { "cloudwatch:namespace" = "/aws/sagemaker/Endpoints" }
            }
          },
    

          # in the DataEngineer policy's Statement list
          {
            Sid      = "GlueJobMetrics"
            Effect   = "Allow"
            Action   = ["cloudwatch:PutMetricData"]
            Resource = "*"
            Condition = {
              StringEquals = { "cloudwatch:namespace" = "Glue" }
            }
          },
    

The endpoint picks the permission up without a redeploy: on the reference account, CPU and memory metrics appeared about three minutes after the apply. Glue metrics appear from the next job run.

**Before you re-run a Glue job on a stack that already has output**, add two exact keys to the `S3DataPrefixesReadWrite` resource list in the same DataEngineer policy:

              "${local.bucket_arn}/processed_$folder$",
              "${local.bucket_arn}/features_$folder$"
    

Re-running a job that writes with `.mode("overwrite")` makes Glue write a `<parent>_$folder$` marker at the bucket root, outside the prefixes Lab 2 granted. Without these keys the re-run fails with `AccessDenied` naming one of them. That's an IAM gap, not your script. The Lab 2 handout now includes them. A first run on a freshly applied stack doesn't need them.

> **Added Wed Nov 18, 2026.** Found on the reference run: before these grants, `list-metrics` returned nothing in either namespace.

Tasks
-----

### Task 1 — Five-Layer Monitoring Implementation (35 points)

Implement monitoring across all five layers for the NorthStar churn model. All layers must surface in a single **CloudWatch Dashboard** named `NorthStar-AI-Platform`.

Layer

What to Monitor

Tool

Threshold

**Infrastructure**

SageMaker endpoint CPU, memory

CloudWatch Metrics

CPU > 80% → alert

**Pipeline**

Glue job success/failure rate

CloudWatch Events

Any failure → P3 alert

**Model**

Data drift (PSI on top 3 features)

Evidently, run as a processing job

PSI > 0.2 → alert (metric published by you)

**Application**

Inference latency p50, p95, p99

CloudWatch Metrics

p95 > 200 ms → alert (`ModelLatency` threshold `200000` — see note)

**Business**

Daily churn alert volume (proxy)

CloudWatch Custom Metric

Volume drop >30% vs. 7-day avg → alert

> **`ModelLatency` is emitted in MICROSECONDS.** Every latency threshold in this lab is written in milliseconds because that is how humans and SLAs talk, but CloudWatch does not. 200 ms is `200000`; 500 ms is `500000`. Writing `200` builds an alarm that trips at 0.2 ms — well below a healthy endpoint's normal latency, measured at roughly **4,100 µs (4.1 ms)** on `ml.m5.large` in Lab 5. That alarm sits in `ALARM` permanently and any automation wired to it fires against a healthy system. Verified on AWS 2026-07-30. Check the `Unit` field in `get-metric-statistics` output before setting any threshold.
> 
> **`CPUUtilization` is summed across cores, and its first minute is junk.** SageMaker reports the sum of each vCPU's utilization, so on the 2-vCPU instances this course uses (`ml.t2.medium`, `ml.m5.large`) the range is **0–200%**, not 0–100%. A threshold of `80` therefore fires at 40% of the machine, which is a conservative, defensible reading; for 80% of the whole machine, use `160`, or metric math that divides by the vCPU count. Separately, the **first datapoint after an endpoint reaches `InService` is not a real measurement**: on the 2026-11-21 reference run it read **1,101%** on champion and 519% on canary, beyond what a 2-vCPU instance can report, and every later minute sat at 0.1–0.9% while serving 900 requests. Evaluate a CPU alarm over at least three 5-minute periods so that one point cannot trip it, and say in Task 3 which reading of "80%" you chose.
> 
> Related: the **first invocation after a deploy runs ~6x slower** (~24,000 µs measured) as the container warms. An alarm with `EvaluationPeriods: 1` will trip on your own deployment.
> 
> **Requirements:** - A **baseline** exported from your Lab 2 training feature set — a CSV of the **11 features the endpoint receives** — uploaded to `s3://<bucket>/monitoring/baseline/`. - A **drift analysis run** — Evidently executed as a processing job against your captured inference data, producing `drift_report.json` and `drift_violations.json`. Commit both. - At least one custom CloudWatch metric pushed programmatically (business layer) - Dashboard JSON exported and committed to `monitoring/dashboards/northstar-dashboard.json`

**Running the drift analysis.** The launcher uploads the analysis script, checks that captured data actually exists, and submits the processing job:

    python monitoring/run_evidently_job.py \
      --bucket northstar-dev-data-<account> \
      --role-arn arn:aws:iam::<account>:role/northstar-dev-ModelMonitorExecution \
      --endpoint northstar-churn-prod \
      --variant champion
    

The job runs the stock SageMaker scikit-learn container and `pip install`s Evidently at start-up. Two details in that command are load-bearing:

    683313688378.dkr.ecr.us-east-1.amazonaws.com/sagemaker-scikit-learn:1.4-2-py312-cpu-py3
    pip install evidently==0.7.21
    

> **The `py312` tag is required.** Evidently needs **Python ≥ 3.10**. The older `sklearn 1.2-1` processing image ships an earlier Python and the install fails. If you copy an image URI from an older tutorial, this is what breaks.
> 
> **Pin the version.** Evidently's API broke at 0.7 — `column_mapping` was replaced by `DataDefinition`, and you can no longer hand a Report a bare DataFrame; it must be wrapped in a `Dataset`. Most tutorials online predate this and fail with an `ImportError`. An unpinned install also means your lab breaks the day upstream ships 0.8.
> 
> **You do not need a NAT gateway for the `pip install`.** A processing job launched without a VPC config has egress through SageMaker's managed network. Verified 2026-08-07.

**Expect alarming-looking pip output that is not an error.** Installing Evidently upgrades `protobuf` and `urllib3` past the versions the sklearn container pins, and pip says so loudly:

    ERROR: pip's dependency resolver does not currently take into account all the
    packages that are installed. This behaviour is the source of the following
    dependency conflicts.
    sagemaker-sklearn-container 2.0 requires protobuf==3.20.2, but you have protobuf 7.35.1
    

**The job succeeds anyway** — nothing in the drift analysis uses those packages. Verified. But note the consequence: `botocore` inside that container is now on an unsupported `urllib3`, so **do not try to call `put-metric-data` from inside the job.** Publish your metric from your laptop after the job returns: read `drift_violations.json` from S3 and call `put-metric-data` there. Writing that publisher is part of Task 1.

**Also log each drift run to your MLflow App.** You created it in Lab 3 for training runs; drift belongs there too:

    import mlflow
    mlflow.set_tracking_uri(APP_ARN)
    mlflow.set_experiment("northstar-drift")
    
    with mlflow.start_run(run_name=f"drift-{job_name}"):
        mlflow.log_params({"baseline_records": s["baseline_records"],
                           "captured_records": s["captured_records"],
                           "variant": "champion"})
        for feat, d in s["per_feature"].items():
            mlflow.log_metric(f"{d['method']}_{feat}", d["value"])
        mlflow.log_metric("violation_count", s["violation_count"])
        mlflow.log_artifact("drift_report.html")
    

**Why bother, when the numbers are already in CloudWatch?** Because they answer different questions. CloudWatch tells you _what drift is right now_ and pages someone when it crosses a line. MLflow tells you _how drift has moved across runs_ and lets you put a drift measurement next to the training run of the model that produced it. When you eventually retrain, the question is "has the world moved far enough from what this model was trained on?" — that is a comparison between a drift run and a training run, and only MLflow holds both.

CloudWatch also expires custom metrics after 15 months and cannot store the HTML report. `log_artifact` keeps the full Evidently report attached to the run that produced it.

**Capture is partitioned per variant** — `datacapture/<endpoint>/<variant>/<yyyy>/<mm>/<dd>/<hh>/`. If you ran a two-variant canary in Lab 5, point the job at one variant's prefix, and say in your write-up which one and why.

Reference run, verified 2026-08-07 on `ml.t3.medium`: 10,000 baseline rows against 800 captured records, **1 min 59 s** billed. Output:

    feature                      test         value   thresh  drift
    days_since_last_purchase     psi         0.0227      0.2    no
    purchase_frequency_30d       psi         6.8354      0.2   YES
    avg_order_value              psi         1.3880      0.2   YES
    category_diversity_score     ks          0.8945     0.05    no
    total_spend_90d              ks          0.7629     0.05    no
    

Your numbers will differ; the _shape_ of the output should not.

> **The one thing most likely to make your results silently wrong.**
> 
> **Evidently returns a different kind of number depending on the test.** PSI returns a **distance statistic** — it _rises_ with drift, so drift means `value > threshold`. KS returns a **p-value** — it _falls_ with drift, so drift means `value < threshold`. Measured on synthetic data as the mean shift increases:
> 
> mean shift
> 
> `ks` (p-value)
> 
> `psi` (statistic)
> 
> 0
> 
> 0.272552
> 
> 0.0235
> 
> 2
> 
> 0.000000
> 
> 0.0472
> 
> 5
> 
> 0.000000
> 
> 0.2757
> 
> 15
> 
> 0.000000
> 
> 2.3176
> 
> They move in **opposite directions.** If you loop over mixed tests with one `if value > threshold`, KS is inverted and reports **no drift on maximally drifted data**, because `0.0` is not greater than `0.05`. Nothing errors. Your report looks clean. This is the single most dangerous defect available in this lab, and it is a reasoning error, not an infrastructure one — no amount of AWS debugging will find it.
> 
> **Two more that will cost you a run:**
> 
> **1\. Baseline the 11 features the _endpoint_ receives** — not the full training frame. `churn_label` is the target and `churn_risk_score` is the Lab 3 recency baseline; neither is a model input. A baseline over 12 or 13 columns produces schema noise that never names its real cause.
> 
> **2\. Do not invoke with batched rows if you intend to monitor the traffic.** Send more than one CSV row per request and the whole payload is captured as a single string, so 200 batched predictions become one row in your comparison window. Score one row per request.
> 
> **3\. Use at least ~500 predictions in the comparison window.** A small window manufactures drift that is not there. The analysis script warns you when the window is under 500 rather than letting you believe a false positive.

**Rubric:**

Item

Points

Pass Criteria

All 5 layers visible in CloudWatch Dashboard

15

`monitoring/dashboards/northstar-dashboard.json` binds a real metric for each layer, and sections 5–9 of `docs/lab6-monitoring-output.txt` show data for it. The TA cannot open your dashboard; see _Submitting Lab 6_

Evidently baseline **and** drift analysis run

10

A committed baseline CSV over the 11 endpoint features, **and** `drift_report.json` + `drift_violations.json` from an Evidently processing job over captured data. A Model Monitor schedule is NOT required and cannot be created — see the note above.

Custom metric pushed for business layer

5

`aws cloudwatch get-metric-statistics` returns data for the custom metric

Dashboard JSON committed

5

`monitoring/dashboards/northstar-dashboard.json` is valid CloudWatch Dashboard JSON

> **Grading standard carried forward from Lab 5:** prefer _observed_ evidence over configuration screenshots. A `drift_violations.json` with real numbers in it beats a console screenshot of a job that has never executed.

### Task 2 — Drift Detection Plan (15 points)

Write a drift detection plan for the NorthStar churn model in `docs/lab6-runbook.md`.

**Required content:** 1. **Drift types most likely for this domain**: Which of (data drift, concept drift, model degradation) are most likely for customer churn prediction in retail? Justify with reference to NorthStar's business context (seasonal promotions, catalog changes, economic shifts). 2. **Statistical tests chosen**: For each feature you monitor, specify the test (PSI, KS, or JSD), the baseline window, and the threshold. 3. **Concept drift detection**: The churn label is only observable after the full 90-day holdout window has elapsed, so ground truth for a prediction made today does not exist until three months from now. How will you detect concept drift in the meantime? Propose a proxy signal and state its lag.

**Rubric:**

Item

Points

Pass Criteria

Drift type analysis references NorthStar specifics

5

Mentions at least one NorthStar-specific driver (e.g., holiday promotions, catalog refresh)

Statistical test specified per feature with threshold

5

At least 3 features have named tests and numeric thresholds

Concept drift proxy proposed and reasoned

5

Proposes a specific observable signal (e.g., model score distribution shift, early return rate)

### Task 3 — Alert Architecture (15 points)

Define the full alert set for the NorthStar churn model and offer generation system in `monitoring/alerts/`.

**Required deliverable:** An alert specification document or CloudWatch Alarms Terraform config covering:

*   At least **6 alerts** with assigned P1–P4 severity tiers
*   Escalation path for each tier (P1: wake on-call + page manager; P2: on-call; P3: Slack + ticket; P4: ticket only)
*   At least **1 suppression rule** for a realistic alert-storm scenario (e.g., "suppress P3 model drift alerts during scheduled retraining window")

**Rubric:**

Item

Points

Pass Criteria

≥6 alerts with severity tiers

8

All 6 alerts have P-tier assigned; distribution across P1–P4 is reasonable

Escalation paths documented

4

Each severity tier has a named escalation action

≥1 suppression rule

3

Suppression rule names the condition and the alerts it suppresses

### Task 4 — SLO Design (15 points)

Define SLOs for the NorthStar churn prediction model in `docs/lab6-runbook.md`.

**Required SLOs** (all four):

SLO

Target

SLI (Good Events / Total Events)

Error Budget

Deployment Freeze Trigger

Availability

99.5%

Successful predictions / total requests

Latency (p95)

**< 20 ms** (`ModelLatency` ≤ `20000`)

Requests completing < 20 ms / total requests

Prediction Quality

Recall@10% ≥ 0.25 on weekly sample

Weekly sample passing threshold / total weekly samples

Fairness

Recall gap across loyalty tiers ≤ 10pp

Weeks within fairness threshold / total weeks

Fill in the Error Budget (in minutes/month or events/month) and the Deployment Freeze Trigger for each SLO.

> **Why the prediction-quality target is 0.25 and not something rounder.** With roughly 22% positives in the population, scoring only the top 10% caps achievable recall near **0.45** — you cannot retrieve more churners than fit in the decile you are allowed to contact. The Lab 3 reference model achieves **0.3106** (`train_reference.py`, measured 2026-08-02, registry v4), and Lab 4's promotion gate is **≥ 0.25**. Setting the SLO above the gate that let the model ship would put it in breach on the day it launched. An SLO your system fails at launch is not a target; it is a broken alarm you will learn to ignore.
> 
> **Why the latency SLO is 20 ms while the Task 1 alert fires at 200 ms.** These are different numbers doing different jobs, and conflating them is the most common SLO mistake in industry. An **SLO** is a promise measured over a month and spent down as an error budget. An **alert threshold** is the point at which you wake a human. Measured steady-state p95 on this endpoint is ~4.15 ms, so a 200 ms SLO would be met 48x over — free, unbreachable, and it would teach you nothing. At 20 ms you keep a healthy ~5x margin, but the ~24,000 µs cold start on every deployment _does_ breach it. That is the intended lesson: your own deploys consume your error budget, which is precisely why error budgets govern deployment freezes.

**Rubric:**

Item

Points

Pass Criteria

All 4 SLOs complete with error budgets

10

Each row has a numeric error budget

Deployment freeze triggers are actionable

5

Each trigger is a specific condition (not "if SLO is at risk")

### Task 5 — Runbooks (20 points)

Write complete runbooks for **two** failure scenarios in `docs/lab6-runbook.md`. Choose from: - A: Data drift detected (PSI > 0.2 on `days_since_last_purchase`) - B: Inference latency spike (p95 > 500 ms — `ModelLatency` > `500000` — for > 5 minutes) - C: Feature Store unavailable (online store read failures) - D: Fairness guardrail breach (recall gap exceeds 10pp between loyalty tiers)

**Each runbook must follow this structure:**

    ## Runbook: [Failure Mode Name]
    
    ### Detection
    - Alert name and threshold that triggers this runbook
    - Secondary signals that confirm the failure
    
    ### Triage (< 5 minutes)
    - Step 1: [specific action]
    - Step 2: [specific action]
    
    ### Containment Options
    - Option A: [what it does, when to choose it]
    - Option B: [what it does, when to choose it — e.g., graceful degradation fallback]
    
    ### Escalation
    - Trigger for escalating beyond on-call: [specific condition]
    - Who is paged: [role, not person]
    - SLA for response: [minutes]
    
    ### Resolution Verification
    - How do you confirm the issue is resolved?
    - What metric must return to normal range?
    
    ### Post-Incident Actions
    - Within 24 hours: [specific action]
    - Postmortem required: [yes/no — state the condition that requires one]
    

**Rubric:**

Item

Points

Pass Criteria

Both runbooks complete with all sections

10

No section is "TBD" or empty

Containment options include a graceful degradation fallback

6

At least one option describes what the system does when it cannot recover immediately

Resolution verification is observable

4

Names a specific metric or CloudWatch alarm state, not "the system feels normal"

Traps Already Mapped — do not rediscover
----------------------------------------

These cost previous runs of this course real time and real money. They are not hypothetical.

1.  **PSI and KS move in opposite directions.** PSI is a statistic (drift when `>` threshold); Evidently reports KS as a p-value (drift when `<` threshold). One comparison operator cannot serve both, and getting it wrong reports _no drift on maximally drifted data_ without erroring. Verified 2026-08-07.
2.  **Processing-job quota defaults to 0 for every non-burstable instance.** Not low — zero. Only `ml.t3.{medium,large,xlarge}` have a non-zero default. Endpoint, training and processing quotas are three separate numbers per instance type; one being fine says nothing about the others. `ml.t3.medium` is sufficient for Evidently. Verified 2026-07-31.
3.  **`ModelLatency` is in microseconds.** 200 ms is `200000`. Every latency threshold in this lab depends on this. Verified both directions on AWS: `200000` stayed `OK`, `1000` alarmed in under a minute.
4.  **Cold start is ~6x steady-state latency** (~24,000 µs vs ~4,150 µs). An alarm with `EvaluationPeriods: 1` trips on your own deployment.
5.  **Endpoint configs are immutable.** Data capture cannot be added to a running endpoint; you must roll a new config.
6.  **Endpoints bill hourly until deleted.** Rolling back to weight 0 does not stop the charge.
7.  **Any timer you build outlives your endpoint.** SageMaker monitoring schedules are closed to you, but an EventBridge rule or cron loop you write yourself has exactly the same failure mode: it keeps launching billable processing jobs after the endpoint is gone. If you automate the drift run, delete the trigger explicitly.
8.  **Burstable instances cannot be auto-scaling targets** (carried from Lab 5).
9.  **IAM propagation lag ~30 s** — re-running immediately shows the _old_ error and looks like your fix failed.
10.  **Non-ASCII in AWS-facing `description` fields** — some services reject em dashes, others accept them, so failures look arbitrary.
11.  **Console Resource Explorer lags hours.** Verify against the live API.
12.  **Auto-scaling does NOT orphan scalable targets** on endpoint deletion. Verified. Do not "fix" this non-problem.
13.  **Your own test traffic is in the capture.** `canary_deploy_realtime.py` checks the 90/10 split by sending `sample.csv` 200 times, so about 181 copies of one row land in the champion window. On clean traffic that alone produced KS p = 0.0000 on two features. The kit's `load_capture` drops byte-identical payloads and prints how many; read that line. Verified 2026-11-18.
14.  **Glue task metrics miss driver failures.** A transform run that died on an S3 AccessDenied reported `numFailedTasks` = 0. Alarm on the job's state-change event (EventBridge, `Glue Job State Change`, state `FAILED`/`ERROR`/`TIMEOUT`), which is what the Task 1 table means by CloudWatch Events. Verified 2026-11-18.
15.  **No metrics is not the same as healthy.** An empty `/aws/sagemaker/Endpoints` or `Glue` namespace means a missing permission (Prerequisite 3), not an idle system. Verified 2026-11-18.
16.  **`CPUUtilization` is a per-core sum, and the first minute lies.** 0–200% on a 2-vCPU instance; the first datapoint after `InService` read 1,101% while the endpoint was idle. A CPU alarm on one 5-minute period trips on your own deploy, exactly like the latency cold start. Verified 2026-11-21.

Teardown (required — read before you submit)
--------------------------------------------

**Teardown is a gate, not a rubric line.** An endpoint or drift-automation trigger still running after the deadline is a **10-point deduction**, applied on top of the gate.

    bash scripts/teardown-lab6.sh
    

Order matters. Stop **any timer or in-flight processing job first**, then delete the endpoint. Anything on a schedule keeps launching processing jobs that bill on their own instances, and it will happily do so long after the endpoint it was pointed at is gone.

Teardown must remove, at minimum: - Any EventBridge rule or cron trigger you built to automate the drift run - In-flight processing jobs - The endpoint, endpoint config, and both SageMaker Models - CloudWatch alarms created for Task 1 and Task 3 - Any scaling target left from Lab 5

Then confirm with an independent all-region sweep, as in Labs 2–5. Custom CloudWatch metrics cannot be deleted — they expire after 15 months of no data. That is expected. Metrics are billed by the hour only while you send data, so once you stop publishing they cost nothing.