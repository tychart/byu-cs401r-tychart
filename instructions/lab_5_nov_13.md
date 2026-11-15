 Lab 5: Deployment & Scaling + Security body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif; line-height:1.55;max-width:52rem;margin:2rem auto;padding:0 1.25rem;color:#1a1a1a} code{background:#f4f4f4;padding:.12em .35em;border-radius:3px;font-size:.92em} pre{background:#f4f4f4;padding:1rem;border-radius:5px;overflow-x:auto} pre code{background:none;padding:0} table{border-collapse:collapse;width:100%;margin:1rem 0} th,td{border:1px solid #ccc;padding:.5rem .6rem;text-align:left;vertical-align:top} th{background:#f0f0f0} blockquote{border-left:4px solid #c8102e;margin:1rem 0;padding:.4rem 1rem;background:#fafafa} h1,h2,h3{line-height:1.25} hr{border:none;border-top:1px solid #ddd;margin:2rem 0}

Lab 5: Deployment & Scaling + Security
======================================

**Assigned:** Thu Oct 29 | **Due:** Sat Nov 14, midnight **Chapters:** _Deployment & Scaling_, _Security, Privacy & Compliance_ **Builds on:** Labs 1–4 — deploys your Lab 3 churn model to production

Objective
---------

Ship the NorthStar churn model to production using a controlled deployment strategy, and document the security and privacy posture required to deploy customer data models in an enterprise environment. After this lab, the churn model is live. The offer generation or agent system remains in staging — it will be promoted in Lab 6 after monitoring is in place.

Starter Kit (Canvas: Lab 5)
---------------------------

*   `scripts/teardown-lab5.sh` — deletes everything this lab can leave billing, verifies against the live API, and writes `docs/lab5-teardown-output.txt`, the evidence file the teardown gate checks. It is the only file in the kit.

Everything else you need already exists in your repo from Labs 1–4: the trained model, the Model Registry group, the three IAM roles, and the CI/CD build. This lab is about what you do with them.

> **Added Thu Nov 5, 2026.** The handout always told you to run `scripts/teardown-lab5.sh`, but no starter kit shipped it, so Lab 5 had no kit until this date. If you started earlier, copy the script into your repo now. Two other changes landed the same day: a corrected security step for `buildspec.yml` (under _Submitting Lab 5_) and a fifth prerequisite, an IAM statement for data capture.
> 
> **Updated Sat Nov 7, 2026.** A sixth prerequisite makes the 7-day data-capture lifecycle rule permanently delete on your versioned bucket. The _Teardown_ section gained two Lab 2 notes: wait about 15 minutes after a Glue job before running `scripts/teardown-lab2.sh`, and replace that script with the current Lab 2 kit version first. Each rubric table also gained an **Evidence** column naming the file the TA grades. No criteria or points changed. All of this was announced on Canvas on Nov 10.

* * *

Getting Your Repository
-----------------------

Keep working in the repository you created for Lab 1, `cs401r-<your-netid>`. This lab extends the platform you already built; **do not start a new repository.**

Lab 5 ships **one** new file. Download the Lab 5 starter kit from Canvas (or copy it from [https://github.com/byu-cs401r4-f26/cs401r-lab5-template](https://github.com/byu-cs401r4-f26/cs401r-lab5-template)) into your existing repository, so that it sits at `scripts/teardown-lab5.sh`. Add it to what you have — do not replace anything.

* * *

Submitting Lab 5
----------------

Read this section before you deploy anything. Most of the Task 1 evidence can only be captured **while the endpoint is live**, and the lab requires you to delete the endpoint before you submit. Once the endpoint is gone, that evidence cannot be recreated without deploying again and paying for it again.

### What you submit in Canvas

1.  Commit everything in the table below to `main`.
2.  Tag that commit and push the tag:

`bash git tag lab5-submit git push origin main lab5-submit`

3.  Submit **your repository URL** in Canvas. Do not submit the tag name. It is always `lab5-submit` for this lab, and the TA looks for it.

The TA grades `git checkout lab5-submit`, so anything you push afterwards while starting the next lab does not change this lab's grade. **If you forget the tag, you are graded at your last commit before the Canvas deadline** — which, if you have already started the next lab, may not be the work you meant to submit. Tag it.

**The TA grades your repository, never your AWS account.** By the deadline your endpoint must be deleted, so nothing in AWS is left to inspect. If the evidence is not committed, the TA treats the task as not done. **CLI output is the evidence.** Screenshots are optional. The console lags the live API by hours, so a screenshot proves nothing the CLI output does not.

### The complete list

File names under `docs/` are exact. File names under `deployment/configs/` are the ones used by the commands below. The rubric requires the directory, and keeping these names means the commands work as written.

File

Task

What it must show

`docs/lab5-deployment-output.txt`

1

Sections 0–6 from the capture block below: model approval, both variants and their weights, auto-scaling (or the documented rejection), the rollback alarm and its state, the observed traffic split, the split after rollback, and the post-teardown check

`deployment/configs/endpoint-config-canary.json`

1, 5

Two production variants (`champion`, `canary`) at 9:1, with `DataCaptureConfig` enabled for Lab 6

`deployment/configs/rollback-alarm.json`

1, 2, 5

The rollback trigger as code: metric, statistic, numeric threshold, **correct units** (`ModelLatency` 200 ms is `200000`)

`deployment/configs/scalable-target.json` and `scaling-policy.json`

1, 5

Target tracking on `SageMakerVariantInvocationsPerInstance` at 1000, cooldowns 60 s out / 600 s in. **Required even if your quota never arrived.** On that path these files are the scaling design you would have applied

`deployment/configs/rollback-action.sh`

1

The `update-endpoint-weights-and-capacities` call that sets the canary to weight 0

`deployment/configs/sample.csv`

1

The payload you used to invoke the endpoint: one header-less row of features in training order

`docs/lab5-deployment-plan.md`

1, 2

The seven required sections, 600–900 words. Includes who approved the model, the 48 h → 60 min compression, and a rollback threshold that matches `rollback-alarm.json`

`docs/lab5-security-assessment.md`

3, 4

The STRIDE table, the seven-asset classification table, and the privacy impact assessment with its four sections

`buildspec.yml`

5

At least one security validation step (see the note below the table)

`.gitignore`

5

Still excludes `.env`, `terraform.tfvars` and `*.tfstate`

`docs/lab5-teardown-output.txt`

gate

Written by `scripts/teardown-lab5.sh` (the Lab 5 starter kit); every line reads `OK`. **Task 1 is capped at half credit without it**

**Batch Transform path:** `docs/lab5-deployment-output.txt` holds the `APPROVED` quota request, `aws sagemaker describe-transform-job` for both the incumbent and the candidate job, and section 0 below. Add `docs/lab5-batch-comparison.md` with the two score distributions and the disagreement rate. Your rollback trigger, for example a maximum disagreement rate, still goes in `deployment/configs/`. Skip the endpoint config, scaling and traffic-split files.

**The security step in `buildspec.yml`.** The `bandit` block left commented out in the Lab 4 buildspec **does not parse if you uncomment it as is.** The multi-line `python -c` contains `if highs:`, which YAML reads as a mapping key (trap 9 below), so CodeBuild rejects the whole file. Replace that block with these three lines in `pre_build`. `-lll` reports only HIGH severity findings, and bandit exits 1 if it finds any, so the step can fail the build:

          - echo "Running security scan"
          - pip install --quiet bandit
          - bandit -r models data -lll
    

### How to capture the evidence: three windows

You capture evidence at three points: while the canary is live, after the rollback, and after teardown. Run every block from the repo root.

**Before window 1, create `deployment/configs/sample.csv`.** The endpoint expects one header-less CSV row with your model's features in training order. That order is `FEATURE_COLUMNS` in your Lab 4 `models/churn/churn_model.py`:

    B=northstar-dev-data-$(aws sts get-caller-identity --query Account --output text)
    mkdir -p /tmp/channel && aws s3 cp s3://$B/features/customers/ /tmp/channel/ --recursive
    python3 -c '
    import sys, glob, pandas as pd; sys.path.insert(0, "models/churn"); import churn_model
    df = pd.concat(pd.read_parquet(p) for p in glob.glob("/tmp/channel/**/*.parquet", recursive=True))
    df[churn_model.FEATURE_COLUMNS].head(1).astype(float).to_csv("deployment/configs/sample.csv", header=False, index=False)'
    cat deployment/configs/sample.csv
    

**Helpers.** Paste these into each new terminal before you run a capture block. `traffic N` invokes the endpoint N times and counts which variant answered each call:

    OUT=docs/lab5-deployment-output.txt
    EP=northstar-churn-prod
    cap () { echo; echo "===== $1  ($(date -u +%Y-%m-%dT%H:%M:%SZ)) ====="; }
    traffic () {
      python3 - "$1" <<'PY'
    import boto3, collections, sys
    rt = boto3.client("sagemaker-runtime", region_name="us-east-1")
    body = open("deployment/configs/sample.csv", "rb").read()
    c = collections.Counter(
        rt.invoke_endpoint(EndpointName="northstar-churn-prod", ContentType="text/csv",
                           Body=body)["InvokedProductionVariant"]
        for _ in range(int(sys.argv[1])))
    print(" / ".join(f"{k} {v}" for k, v in sorted(c.items())), f"  (n={sum(c.values())})")
    PY
    }
    

**Window 1: canary live at 9:1, rollback alarm created, before you shift any weights.** This block creates the file. Windows 2 and 3 append to it.

    {
      echo "Lab 5 deployment evidence - account $(aws sts get-caller-identity --query Account --output text)"
      cap "0. Model Registry: versions and approval status"
      aws sagemaker list-model-packages --model-package-group-name northstar-churn-models \
        --query 'ModelPackageSummaryList[].[ModelPackageVersion,ModelApprovalStatus,CreationTime]' --output table
      cap "1. describe-endpoint: both variants and their weights"
      aws sagemaker describe-endpoint --endpoint-name $EP \
        --query '{Status:EndpointStatus,Config:EndpointConfigName,Variants:ProductionVariants[].{Name:VariantName,Weight:CurrentWeight,Instances:CurrentInstanceCount}}'
      aws sagemaker describe-endpoint-config \
        --endpoint-config-name "$(aws sagemaker describe-endpoint --endpoint-name $EP --query EndpointConfigName --output text)" \
        --query 'ProductionVariants[].[VariantName,ModelName,InstanceType,InitialVariantWeight]' --output table
      cap "2. auto-scaling: register attempt, live targets and policies, quota requests"
      aws application-autoscaling register-scalable-target --cli-input-json file://deployment/configs/scalable-target.json
      aws application-autoscaling describe-scalable-targets --service-namespace sagemaker
      aws application-autoscaling describe-scaling-policies --service-namespace sagemaker
      aws service-quotas list-requested-service-quota-change-history --service-code sagemaker --region us-east-1 \
        --query 'RequestedQuotas[].[QuotaName,DesiredValue,Status,Created]' --output table
      cap "3. rollback alarm: definition as code, then live state"
      cat deployment/configs/rollback-alarm.json
      aws cloudwatch describe-alarms --alarm-name-prefix northstar-churn-rollback \
        --query 'MetricAlarms[].[AlarmName,MetricName,ExtendedStatistic,Threshold,EvaluationPeriods,StateValue]' --output table
      cap "4. observed traffic split at 9:1"
      traffic 200
    } 2>&1 | tee "$OUT"
    

Section 2 works on both auto-scaling paths. On `ml.m5.large`, you have already run `register-scalable-target` and then `put-scaling-policy`. Running the register call again just updates the existing target, and the policy appears in the output. On `ml.t2.medium`, the register call fails with the burstable-instance `ValidationException`, and **that error, captured in the file, is your evidence**, along with your pending quota request. Name your alarm with the `northstar-churn-rollback` prefix. Section 3 and the teardown script both look for that prefix.

**Window 2: after the rollback.** Do the rollback even if the canary was healthy. Section 5 is required evidence that the rollback control works. Run `bash deployment/configs/rollback-action.sh`, wait for `InService` (about 90 seconds), then:

    {
      cap "5. after rollback: weights, then observed split"
      aws sagemaker describe-endpoint --endpoint-name $EP \
        --query 'ProductionVariants[].[VariantName,CurrentWeight]' --output text
      traffic 100
    } 2>&1 | tee -a "$OUT"
    

The canary must show 0 calls, so it does not appear in the count at all. If you also promote the canary, label that capture `5b` and append it the same way.

**Window 3: after teardown.** Run `bash scripts/teardown-lab5.sh`. It writes `docs/lab5-teardown-output.txt`. Then:

    {
      cap "6. after teardown: live API"
      echo "endpoints:        $(aws sagemaker list-endpoints --query 'length(Endpoints)' --output text)"
      echo "endpoint configs: $(aws sagemaker list-endpoint-configs --query 'length(EndpointConfigs)' --output text)"
      echo "scalable targets: $(aws application-autoscaling describe-scalable-targets --service-namespace sagemaker --query 'length(ScalableTargets)' --output text)"
    } 2>&1 | tee -a "$OUT"
    

All three must read `0`.

### Before you tag

Open `docs/lab5-deployment-output.txt` and read it. An `AccessDenied` or `Could not connect` line where a table should be means that section captured nothing. Re-run it while the endpoint is still up, not after. Then:

    grep -c '^===== ' docs/lab5-deployment-output.txt        # 7 (sections 0-6), or more if you added 5b
    grep '"Threshold"' deployment/configs/rollback-alarm.json # ModelLatency: 200000, not 200
    wc -w docs/lab5-deployment-plan.md                        # 600-900
    grep -c ' OK$' docs/lab5-teardown-output.txt              # 6
    bash scripts/check-secrets.sh                             # CLEAN
    git add docs/ deployment/ buildspec.yml .gitignore
    git commit -m "Lab 5: deployment, security assessment, evidence"
    git tag lab5-submit && git push origin main lab5-submit
    

If your Lab 4 CI stack is still deployed, this push starts a pipeline run and a spot training job, about $0.02. That is harmless, but delete the stack if you have finished with it.

> **Public repositories, deliberately.** You may read how other students approached the problem. Copying their work is plagiarism and is handled under the BYU Honor Code — commit your own. And because these are public: never commit credentials. No `.env`, no `terraform.tfvars`, no AWS keys. Committed secrets are an automatic zero. The provided `.gitignore` already excludes them; do not remove those lines.

* * *

Read This First — Cost
----------------------

**This is the first lab that creates a resource billed by the hour with nothing to stop it.**

A SageMaker real-time endpoint bills from the moment it reaches `InService` until you delete it. It does not idle down, it does not expire, and nothing in SageMaker will remind you. An `ml.t2.medium` endpoint — where this lab starts — is **$0.056/hour**; `ml.m5.large` is **$0.115/hour, about $83/month**. Two variants during a canary is double that. Left running from submission day to the end of term, one forgotten endpoint costs more than the rest of this course combined.

**Rolling back does not stop the bill.** Shifting canary traffic to weight 0 stops it from _serving_; the instance stays provisioned and keeps charging. Only deleting the endpoint stops the charge. Verified.

Consequences:

*   The spec below requires a **compressed monitoring window** — you plan for 48 hours, you _observe_ for 60 minutes. Read Task 1 carefully; do not run a literal 48-hour canary.
*   Teardown is a **gate**, not a rubric line. See the Teardown section.
*   An endpoint still running after the deadline is a **10-point deduction**, applied on top of the teardown gate.

Prerequisites — do this before Task 1
-------------------------------------

Lab 4 registered your model as `PendingManualApproval`. Nothing in Labs 1–4 ever approves it, and you cannot deploy an unapproved package as a governed release.

1.  **Confirm a model package exists.**

`bash aws sagemaker list-model-packages \ --model-package-group-name northstar-churn-models \ --query 'ModelPackageSummaryList[*].[ModelPackageVersion,ModelApprovalStatus]' --output table`

If the group is empty, re-run your Lab 3 training script to produce a version before continuing.

2.  **Approve the version you intend to deploy**, and say so in your deployment plan — who approved, against which metrics.

`bash aws sagemaker update-model-package \ --model-package-arn <arn> --model-approval-status Approved`

The approval decision is part of Task 2's pre-deployment checklist. "It was already approved" is not an answer; a human reviewed metrics and signed off, and your plan names the role that does it.

3.  **If you have just torn down and re-applied Terraform:** the first `terraform apply` after a destroy can fail on `aws_s3_object` refresh — the object it wants to read was removed by the destroy. If it does, run it again; it is not your bug. It does not always happen: a full `scripts/teardown-lab2.sh` followed by `terraform apply` succeeded on the first try on 2026-11-07.
    
4.  **After any IAM policy change, wait ~30 seconds before retrying.** IAM propagation lag means an immediate retry returns the _old_ error and makes a correct fix look broken.
    
5.  **Let your MLEngineer role write data capture.** Task 1 tells you to enable `DataCaptureConfig`, and Lab 6 analyzes what it captures. The endpoint writes that data as its **execution role**, the MLEngineer role, and your Lab 1–2 policy grants S3 access only to `artifacts/*` and `features/*`. Without one more statement, capture fails **silently**. The endpoint reports `InService`, the config says `EnableCapture: true`, and nothing is ever written. This was verified on AWS: 41 invocations, zero objects, no error anywhere. Add this to the MLEngineer policy in your IAM module, then `terraform apply` and wait 30 seconds:
    

`hcl { Sid = "S3DataCaptureWrite" Effect = "Allow" Action = ["s3:PutObject", "s3:AbortMultipartUpload"] Resource = "${local.bucket_arn}/datacapture/*" # your data bucket ARN + /datacapture/* },`

Check it once the endpoint has served traffic for a few minutes: `aws s3 ls s3://northstar-dev-data-<account-id>/datacapture/ --recursive | head` should list `.jsonl` files.

6.  **Make the 7-day capture rule actually delete.** Your Lab 2 `expire-datacapture` rule expires capture after 7 days, but your bucket is **versioned**. On a versioned bucket, expiring an object only hides it behind a delete marker. The captured inputs and scores stay in the bucket as an old version, indefinitely, and keep costing storage. Add one block to that rule in `modules/storage/main.tf`, then `terraform apply`:

`hcl rule { id = "expire-datacapture" # ... status, filter and expiration stay as they are ... noncurrent_version_expiration { noncurrent_days = 1 } }`

Captured data is now hidden at day 7 and permanently deleted a day later (1 day is the shortest S3 allows). S3 removes the leftover delete markers on its own. Add the block **inside** the existing rule rather than as a new rule: `verify-lab2.sh` checks for exactly five lifecycle rules. Confirm it:

`bash aws s3api get-bucket-lifecycle-configuration --bucket northstar-dev-data-<account-id> \ --query "Rules[?ID=='expire-datacapture'].[Expiration.Days,NoncurrentVersionExpiration.NoncurrentDays]" --output text # 7 1`

Nothing you can list changes: objects older than 7 days were already hidden from `aws s3 ls`. What changes is that they are really gone, which your privacy assessment (Task 4) depends on.

**Grading note for prerequisites 5 and 6.** Neither is graded in Lab 5. If you deployed without them, you do not need to redeploy. Add both before Lab 6, which redeploys the endpoint and analyzes the captured data.

Tasks
-----

### Task 1 — Production Deployment (30 points)

Deploy the churn model approved above.

**Deployment approach (choose one — justify your choice in the deployment plan):**

*   **Real-time endpoint** (SageMaker Real-Time Inference) — for low-latency single-record scoring
*   **Batch Transform** (SageMaker Batch Transform) — for nightly batch churn scoring of the full customer base. **Requires a quota request before you can run a single job** — see _Batch Transform path: request transform quota on day one_ below.

**Requirements:**

*   **Controlled rollout — not a direct swap of the endpoint config.** What this means depends on your approach:
*   _Real-time, canary:_ two production variants on one endpoint, new variant at **10% initial traffic weight**, promoted to 100% after a clean monitoring window.
*   _Real-time, blue/green:_ the old endpoint stays `InService` until the new endpoint passes all smoke tests, then traffic cuts over and the old endpoint is deleted.
*   _Batch Transform, parallel run:_ the new model runs as a **shadow job over the same input manifest** as the incumbent; you compare score distributions and disagreement rate before the new model's output feeds anything downstream. There is no traffic weight in batch — the parallel run and the comparison artifact are what earn the points.
*   **Rollback trigger configured with a numeric threshold** — specify the metric and the value. The trigger must exist **as code** in `deployment/configs/` (a CloudWatch alarm definition, Terraform resource, or deployment config), not only as prose in the plan. A threshold nobody wired up is a paragraph, not a control.

> **`ModelLatency` is emitted in MICROSECONDS, not milliseconds.** A 200 ms threshold is `200000`. Writing `200` sets the alarm to 0.2 ms, which is far below a healthy endpoint's normal latency — measured at roughly **4,100 µs (4.1 ms)** on `ml.m5.large` for this model. The alarm goes to `ALARM` immediately and stays there, and a rollback wired to it fires against a perfectly healthy deployment. Both behaviors verified on AWS. Check the `Unit` field in `get-metric-statistics` output before you pick any threshold.

*   **Rollback action.** The canary rollback is `update-endpoint-weights-and-capacities` setting the canary to weight 0. It takes about **90 seconds**; the endpoint reports `Updating` throughout but keeps serving with no dropped requests, and it does **not** stop the canary instance billing.
*   **Auto-scaling policy (real-time only):** target tracking on `SageMakerVariantInvocationsPerInstance` at 1000, scale-out cooldown 60s, scale-in cooldown 600s.

**Start on `ml.t2.medium`.** It is the cheapest real-time instance at $0.056/hr, and it is one of only three endpoint types your new AWS account has any quota for. Deploy the canary, observe the traffic split, wire the rollback alarm — all of that works.

Then try to attach the auto-scaling policy. **It will fail**, and working out why is part of this task. See _Instance selection and quota_ below before you start, so you can plan around it rather than discover it at 2 am. - **Compressed monitoring window.** Your _plan_ documents the production cadence — a 48-hour canary window before promotion. Your _lab execution_ observes for **60 minutes**, then promotes or rolls back. State the compression explicitly in the plan: what a 48-hour window would catch that 60 minutes cannot, and what you would additionally monitor in a real rollout. You are graded on identifying the gap, not on burning two days of endpoint time. - **Everything deleted after the window closes and before submission.** See Teardown.

**Evidence.** CLI output is authoritative; screenshots are optional supporting material. The AWS console's resource views lag by hours and have shown deleted resources as present in this course before — do not rely on them to prove anything. Capture, in `docs/lab5-deployment-output.txt`:

1.  `aws sagemaker describe-endpoint` while live, showing both variants and their traffic weights
2.  `aws application-autoscaling describe-scaling-policies --service-namespace sagemaker` while live
3.  The rollback alarm definition from `deployment/configs/`, plus `describe-alarms` showing its state
4.  **An observed traffic split.** Invoke the endpoint at least 100 times and count the `InvokedProductionVariant` field in the responses. At 9:1 weights the reference run observed **175 champion / 25 canary over 200 calls**. This is stronger evidence than any screenshot: it proves traffic actually split, not merely that a config field was set.
5.  The same count re-run after rollback, showing 0 calls to the canary
6.  Post-teardown proof of no active endpoint (produced by the teardown script)

To smoke-test one variant directly without waiting for the weights to route you there, pass `--target-variant`:

    aws sagemaker-runtime invoke-endpoint --endpoint-name northstar-churn-prod \
      --content-type text/csv --target-variant canary --body fileb://sample.csv out.txt
    

**Timings from the reference run**, so you can plan the 60-minute window: endpoint creation ~7 minutes, `update-endpoint` to a new config ~4 minutes (zero downtime), weight shift ~90 seconds.

#### Instance selection and quota — read this on day one, not on the due date

This part of the lab is deliberately shaped like a real production constraint. You will hit two walls in sequence. Both are real, both are survivable, and the second one has a **waiting period you cannot compress**, so start early.

**Wall 1 — burstable instances cannot be auto-scaling targets.**

You deploy on `ml.t2.medium` and everything works until you run `register-scalable-target`, which fails:

    ValidationException: You cannot register a variant with
    ml.t2.medium instance type as a scalable target.
    

This is not a bug in your configuration, and there is no flag that fixes it. Burstable instances (`ml.t2.*`, `ml.t3.*`) accumulate CPU credits rather than delivering sustained performance, so Application Auto Scaling refuses to manage them — a scaling decision based on a credit-throttled instance would be meaningless. The fix is to move to a non-burstable instance type, and the obvious candidate is `ml.m5.large`.

Note what this cost you: the endpoint deployed _fine_, served traffic _fine_, and failed only at the very last step — **after it had already been billing for several minutes.** A capability you assume is available because the resource looks healthy is a category of production failure worth internalizing.

**Wall 2 — your account almost certainly has zero quota for `ml.m5.large`.**

You switch the instance type, redeploy, and get:

    ResourceLimitExceeded: The account-level service limit
    'ml.m5.large for endpoint usage' is 0 Instances, with current
    utilization of 0 Instances and a request delta of 1 Instance.
    

**This is expected. It is not a mistake you made.**

New AWS accounts ship with a default quota of **0** for almost every on-demand SageMaker instance type. Of 251 endpoint instance types, exactly three have a non-zero default:

Instance type

Default endpoint quota

Auto-scaling target?

`ml.t2.medium`

2

**No** — burstable

`ml.m6g.large`

2

Yes (Graviton/ARM)

`ml.m6g.xlarge`

1

Yes (Graviton/ARM)

`ml.m5.large`

**0**

Yes

AWS raises these limits as an account demonstrates usage, which is why a colleague's older account may work where your new one does not. That difference between "works on my machine" and "works on a fresh account" is exactly what breaks enterprise deployments.

**How to request the increase.**

The quota is adjustable and the request is free. It is `ml.m5.large for endpoint usage`, quota code **`L-614B09FD`**, and it is **regional** — request it in the same region you deploy to (`us-east-1` for this course).

    # Check what you currently have
    aws service-quotas get-service-quota \
      --service-code sagemaker --quota-code L-614B09FD \
      --region us-east-1 --query 'Quota.Value' --output text
    
    # Request an increase. Ask for 2 - enough for a two-variant canary.
    aws service-quotas request-service-quota-increase \
      --service-code sagemaker --quota-code L-614B09FD \
      --desired-value 2 --region us-east-1
    
    # Track it
    aws service-quotas list-requested-service-quota-change-history \
      --service-code sagemaker --region us-east-1 \
      --query 'RequestedQuotas[].[QuotaName,DesiredValue,Status]' --output text
    

You can also do this in the console: **Service Quotas → AWS services → Amazon SageMaker → search `ml.m5.large for endpoint usage` → Request increase at account level.**

**Ask for 2, not 20.** Small, justified requests on standard instance types are routinely approved quickly; large ones attract review and take longer. You need 2 for a two-variant canary. Asking for more delays you and costs you more if you forget a teardown.

> **Timing is the real risk in this lab.** Status moves `PENDING` → `CASE_OPENED` → `APPROVED`, and turnaround has ranged from minutes to several business days. **File this request the day the lab is assigned**, before you need it — you can do the entire `ml.t2.medium` portion of Task 1 while it is in flight. Waiting until the weekend before the deadline is the single most likely way to fail this lab for reasons that have nothing to do with your engineering.

**If your increase has not landed in time**, deploy on `ml.t2.medium`, capture the `register-scalable-target` rejection and your pending quota request as evidence, and write up the scaling design you _would_ have applied. See the rubric — **this path earns full credit on the auto-scaling item.** You are graded on diagnosing and responding to the constraint, not on winning a race with AWS Support.

**A note for Lab 6.** Whatever instance you land on, **enable `DataCaptureConfig`** — Lab 6's monitoring has nothing to analyze without it, and endpoint configs are immutable so it cannot be added later without a redeploy. `ml.t2.medium` supports data capture fully, so an unresolved quota request does not block Lab 6.

#### Batch Transform path: request transform quota on day one

**Skip this section if you are taking the real-time path.**

Batch Transform has its **own** quotas, separate from endpoint quotas, and on a new account every one of them is **0**. All 113 transform instance types default to zero, including `ml.t2.medium`. Your endpoint quota does not carry over, so the first `create-transform-job` fails with:

    ResourceLimitExceeded: The account-level service limit
    'ml.m5.large for transform job usage' is 0 Instances ...
    

This is the same wall as the endpoint quota above, and it has the same cure. **Request it the day the lab is assigned**, before you write any batch code.

**What to request.** Use `ml.m5.large for transform job usage`, quota code **`L-236AE59F`**, in `us-east-1`. It is the cheapest non-burstable transform instance at **$0.115/hour**, and a transform job stops billing when the job ends.

*   **Ask for 1.** One instance is enough to run the incumbent job and then the candidate job over the same input manifest, one after the other. Ask for 2 only if you want both jobs to run at the same time.
*   Do not ask for `ml.m5.xlarge` (`L-7939E4EC`) or for 10 instances like the lecture example. A NorthStar-sized fleet is not needed for this dataset, and larger requests take longer to approve.

**Step by step (CLI):**

    # 1. Confirm the default is 0 (this is what every new account sees)
    aws service-quotas get-aws-default-service-quota \
      --service-code sagemaker --quota-code L-236AE59F \
      --region us-east-1 --query 'Quota.Value' --output text
    
    # 2. Request the increase. 1 instance runs the shadow comparison sequentially.
    aws service-quotas request-service-quota-increase \
      --service-code sagemaker --quota-code L-236AE59F \
      --desired-value 1 --region us-east-1
    
    # 3. Track it until Status is APPROVED
    aws service-quotas list-requested-service-quota-change-history \
      --service-code sagemaker --region us-east-1 \
      --query 'RequestedQuotas[].[QuotaName,DesiredValue,Status]' --output text
    
    # 4. After approval, confirm the applied value is 1 or more
    aws service-quotas get-service-quota \
      --service-code sagemaker --quota-code L-236AE59F \
      --region us-east-1 --query 'Quota.Value' --output text
    

**Step by step (console):**

1.  Open the quota page directly: [ml.m5.large for transform job usage (us-east-1)](https://us-east-1.console.aws.amazon.com/servicequotas/home/services/sagemaker/quotas/L-236AE59F). Or go to **Service Quotas → AWS services → Amazon SageMaker** and search `ml.m5.large for transform job usage`.
2.  Check that the region selector in the top-right reads **US East (N. Virginia)**.
3.  Choose **Request increase at account level**, enter **1**, and submit.
4.  Track the request under **Service Quotas → Quota request history**.

**Reference documentation:**

*   [Requesting a quota increase](https://docs.aws.amazon.com/servicequotas/latest/userguide/request-quota-increase.html) (Service Quotas User Guide)
*   [Amazon SageMaker endpoints and quotas](https://docs.aws.amazon.com/sagemaker/latest/dg/regions-quotas.html)
*   [Batch transform for inference](https://docs.aws.amazon.com/sagemaker/latest/dg/batch-transform.html)
*   [`CreateTransformJob` API reference](https://docs.aws.amazon.com/sagemaker/latest/APIReference/API_CreateTransformJob.html): set `TransformResources.InstanceType` to `ml.m5.large` and `InstanceCount` to `1`

**Evidence.** Put the approved request (step 3 output showing `APPROVED`) in `docs/lab5-deployment-output.txt` alongside the two transform job descriptions (`aws sagemaker describe-transform-job`) and your output comparison.

**If the request has not been approved by Saturday, November 7**, switch to the real-time canary path on `ml.t2.medium`, which your account can run today without any quota request. Say in your deployment plan that you switched and why, and include the pending request as evidence. A week before the deadline is the latest point where switching still leaves time to finish Task 1.

**Rubric:**

Item

Points

Pass Criteria

Evidence (in your `lab5-submit` commit)

Deployment approach justified in the deployment plan

5

Justification references NorthStar's scoring frequency requirements — not generic latency/throughput tradeoffs

`docs/lab5-deployment-plan.md`, section 1

Canary, blue/green, or batch parallel run configured (not direct swap)

12

**Observed** traffic split from ≥100 invocations, parallel endpoints, or a shadow batch job with a documented output comparison — not merely a config field

`docs/lab5-deployment-output.txt` sections 1, 4 and 5; `deployment/configs/endpoint-config-canary.json`. Batch: both `describe-transform-job` outputs in `docs/lab5-deployment-output.txt`, plus `docs/lab5-batch-comparison.md`

Rollback trigger defined with numeric threshold **and present as code**

8

Names the metric (e.g., `ModelLatency` p95) and the threshold value; a matching alarm/config exists in `deployment/configs/`; **units are correct** — a `ModelLatency` threshold of `200` instead of `200000` fails this item

`deployment/configs/rollback-alarm.json`; `docs/lab5-deployment-output.txt` section 3; `deployment/configs/rollback-action.sh`

Auto-scaling configured **or** constraint correctly diagnosed; monitoring-window compression documented

5

**Full credit either way.** Either (a) a scaling policy in CLI output while live on a non-burstable instance, or (b) the `ml.t2.medium` rejection captured, the burstable cause explained in one sentence, a filed quota request shown as evidence, and the intended scaling config written out. Plan states the 48h → 60min compression and what it trades away in both cases.

`docs/lab5-deployment-output.txt` section 2; `deployment/configs/scalable-target.json` and `scaling-policy.json`; `docs/lab5-deployment-plan.md`, section 4

### Task 2 — Operational Deployment Plan (20 points)

Write a deployment plan in `docs/lab5-deployment-plan.md` that a teammate who has never seen this project could execute. Target: 600–900 words.

**Required sections:**

1.  **Deployment strategy and rationale** — why this strategy for this system?
2.  **Pre-deployment checklist** — what must be true before the deployment begins? Include the model-approval step and who performs it.
3.  **Rollback criteria** — exact metric, exact threshold, who makes the call
4.  **Monitoring window** — how long, what you are watching, what constitutes a clean deployment, and the lab-vs-production compression from Task 1
5.  **Stakeholder notifications** — who gets notified at each stage (deployment start, promotion, rollback)
6.  **Post-deployment review** — when it happens, who attends, what artifact it produces
7.  **Resource cleanup** — which resources are deleted after the monitoring window, in what order, and how cleanup is verified

**Rubric:**

Item

Points

Pass Criteria

Evidence (in your `lab5-submit` commit)

Document is executable by a stranger

10

TA review: could a new team member follow this without asking questions? Commands are copy-pasteable; no undefined names

`docs/lab5-deployment-plan.md`

Rollback criteria are numeric and unambiguous

6

Metric name + threshold number stated explicitly, and consistent with the alarm in `deployment/configs/`

`docs/lab5-deployment-plan.md`, section 3, checked against `deployment/configs/rollback-alarm.json`

Stakeholder notification list is complete

4

Names roles (not individuals) and what each receives at each stage

`docs/lab5-deployment-plan.md`, section 5

### Task 3 — Security Assessment (25 points)

Document the security posture of the NorthStar churn model in `docs/lab5-security-assessment.md`.

**3a. STRIDE Threat Model (15 points)**

Apply STRIDE to the churn prediction system. Identify at least **five threats**, distributed across at least **3 STRIDE categories**.

Threat

STRIDE Category

Likelihood (H/M/L)

Impact (H/M/L)

Mitigation

AWS Control

\[e.g., Attacker queries endpoint to infer training data via membership inference\]

Information Disclosure

Medium

High

\[mitigation\]

\[control\]

Your platform already has a least-privilege boundary: the three IAM roles from Lab 2 — `MLEngineer` (SageMaker training and serving, `features/` and `artifacts/`; no Athena or Glue access, since the Lab 3 Athena query runs under your own credentials), `DataEngineer` (Glue and data prefixes), and `ModelMonitor` (CloudWatch plus read-only artifacts). At least one threat's mitigation must reference which of these roles contains the blast radius, and at least one must identify a gap those roles do **not** close.

**3b. Data Classification (10 points)**

Classify all NorthStar data assets by sensitivity tier. For each asset specify: tier (Public / Internal / Confidential / Restricted), encryption standard (SSE-S3, SSE-KMS, or CSE), IAM access policy, and whether the asset can be shared with a third-party vendor.

Assets to classify: customer PII, transaction history, behavioral clickstream, product catalog, model weights, inference logs, Feature Store records.

**Rubric:**

Item

Points

Pass Criteria

Evidence (in your `lab5-submit` commit)

≥5 STRIDE threats across ≥3 categories

10

Table complete; each row has all fields; at least one row maps to an existing Lab 2 IAM role and one names a gap

`docs/lab5-security-assessment.md`, STRIDE table

Mitigations reference specific AWS services

5

Each mitigation names the AWS service and the control — not "use encryption"

`docs/lab5-security-assessment.md`, STRIDE table

All 7 data assets classified

10

Classification table complete; SSE-KMS distinguished from S3-managed encryption with a stated reason for each choice

`docs/lab5-security-assessment.md`, classification table

### Task 4 — Privacy & Compliance Assessment (15 points)

Write a privacy impact assessment for the churn model in `docs/lab5-security-assessment.md`.

**Required sections:**

1.  **Personal data inventory** — what personal data is processed, in which pipeline stage
2.  **Lawful basis** — under GDPR, what is the lawful basis for processing customer purchase history for churn prediction? (Choose one: legitimate interests, contractual necessity, consent — justify your choice.)
3.  **Data minimization** — what data was considered and excluded from training as unnecessary?
4.  **Right to erasure workflow** — NorthStar receives a GDPR deletion request for `customer_id = C00123456`. Describe the steps to remove that customer's data from (a) raw S3 data, (b) the Feature Store, (c) the model training data, and (d) inference logs. Which step is hardest? Why?

**Rubric:**

Item

Points

Pass Criteria

Evidence (in your `lab5-submit` commit)

Lawful basis justified with specifics

5

Names one basis and explains why it applies to NorthStar's retention use case

`docs/lab5-security-assessment.md`, privacy impact assessment

Deletion workflow covers all 4 data stores

6

Each store addressed with a concrete step; the Feature Store answer distinguishes online from offline store

`docs/lab5-security-assessment.md`, privacy impact assessment

Hardest step correctly identified with reasoning

4

Identifies the trained model (or the offline Feature Store's append-only history) and explains why deletion there is not a delete operation

`docs/lab5-security-assessment.md`, privacy impact assessment

### Task 5 — Repository Quality (10 points)

Item

Points

Pass Criteria

Evidence (in your `lab5-submit` commit)

No credentials in code

4

`bash scripts/check-secrets.sh` exits clean; `.env` is in `.gitignore`

Every commit in your history, which the TA scans with `scripts/check-secrets.sh`; `.gitignore`

Deployment config is code (not console clicks)

3

Endpoint config, scaling policy, and rollback alarm live in `deployment/configs/`

`deployment/configs/endpoint-config-canary.json`, `scalable-target.json`, `scaling-policy.json`, `rollback-alarm.json`

Lab 4 CI/CD extended with a security check

3

At least one security validation step in your pipeline definition. **`buildspec.yml` counts** — a CodeBuild phase running a secret scan, dependency audit, or IAM policy lint is full credit; you do not need CodePipeline for this

`buildspec.yml`

Traps Already Mapped — do not rediscover
----------------------------------------

1.  **Endpoints bill hourly until deleted.** The trap this lab exists to teach. Rolling back to weight 0 does not stop the charge.
2.  **`ml.t2.medium` cannot be an auto-scaling target.** Burstable types are rejected by `RegisterScalableTarget`. Moving to `ml.m5.large` fixes it, but that instance has a default account quota of **0** — see _Instance selection and quota_ in Task 1. Both walls are expected; plan for them.
3.  **`ModelLatency` is in microseconds.** 200 ms is `200000`. Normal is ~4,100 µs.
4.  **The XGBoost save warning is benign.** XGBoost 3.x prints _"Saving model in the UBJSON format as default"_; the `sagemaker-xgboost:1.7-1` container loads it correctly. Verified end to end — do not go chasing this one.
5.  **IAM propagation lag ~30s.** After a policy change, an immediate retry shows the old error.
6.  **Non-ASCII in AWS-facing `description` / `Description` fields.** EC2 rejects em dashes, IAM accepts them, so failures look arbitrary. Keep every description ASCII-only.
7.  **First `terraform apply` after a teardown can fail** on `aws_s3_object` refresh. Re-run it. Not every teardown triggers it.
8.  **The console lags hours.** Verify against the live API, never the console index.
9.  **Colon inside an echo string breaks buildspec YAML.** `echo "BUILD: done"` parses as a dict and CodeBuild rejects the whole file before running anything. Relevant if you edit `buildspec.yml` for Task 5.
10.  **Batch Transform quota is 0 on a new account, and it is separate from endpoint quota.** Every transform instance type defaults to zero. Request `ml.m5.large for transform job usage` (`L-236AE59F`) the day the lab opens if you take the batch path. See _Batch Transform path: request transform quota on day one_ in Task 1.

Teardown (required — read before you submit)
--------------------------------------------

    bash scripts/teardown-lab5.sh
    

The Lab 5 script deletes scaling policies and scalable targets, the rollback alarms, endpoints, endpoint configs and SageMaker models, stops in-flight jobs, then verifies against the live API and writes `docs/lab5-teardown-output.txt` — the evidence file this lab is graded on.

> **Auto-scaling does not orphan.** Deleting the endpoint automatically deregisters the scalable target, deletes its scaling policies, and deletes the `TargetTracking-*` alarms that target tracking created for you. Verified directly: registered a target, deleted only the endpoint, and all three were gone within 90 seconds. The teardown script still removes them explicitly so that the run is deterministic and the verification block means something when resources were created by hand.

Use the Lab 5 script rather than `scripts/teardown-lab3.sh`: the Lab 3 script does not delete SageMaker Models or your rollback alarms, does not assert on scaling targets, and writes to `docs/lab3-teardown-output.txt` — the wrong evidence file for this lab.

If you are also finished with the Lab 2 data platform, run `scripts/teardown-lab2.sh` afterwards — and remember `terraform destroy` alone does not fully clean up (see Lab 2's teardown section).

**Replace `scripts/teardown-lab2.sh` with the current Lab 2 kit version before you run it (changed Nov 7).** The earlier version deleted _every_ SageMaker lineage record in the account, including your Lab 4 Model Registry lineage and your Lab 5 endpoint lineage. It also counted other labs' leftover lineage as a failure and printed "Resources may still be billing" when nothing was. Lineage is metadata and is not billed. The current script removes only the Lab 2 feature group's lineage and reports the rest without failing. Get it from the Lab 2 starter kit on Canvas or the [lab2 template repo](https://github.com/byu-cs401r4-f26/cs401r-lab2-template).

**If you ran a Glue job in the last 15 minutes, wait before running `teardown-lab2.sh`.** A Glue job's network interfaces stay attached for several minutes after the job finishes. The script removes only detached ones, so the attached ones are left in the private subnet, and `terraform destroy` then sits on `Still destroying...` for the subnet and security group. Observed 2026-11-07: still attached when the script ran a few minutes after a job, detached about 10 minutes later. If `destroy` is already hanging, open a second terminal and delete the interfaces once they read `available`; `destroy` then finishes on its own:

    for e in $(aws ec2 describe-network-interfaces \
        --filters Name=status,Values=available "Name=description,Values=Attached to Glue*" \
        --query 'NetworkInterfaces[].NetworkInterfaceId' --output text); do
      aws ec2 delete-network-interface --network-interface-id "$e" && echo "deleted $e"
    done
    

Item

Points

Pass Criteria

Evidence (in your `lab5-submit` commit)

Teardown evidence submitted

—

**Gate, not points:** `docs/lab5-teardown-output.txt` shows no endpoints, no endpoint configs, and no registered scaling targets. Task 1 is capped at half credit until produced.

`docs/lab5-teardown-output.txt`. If you tore down by hand before Nov 5: `docs/lab5-deployment-output.txt` section 6, all three counts `0`

Endpoint running after the deadline

−10

Applied in addition to the gate above

`docs/lab5-teardown-output.txt`, timestamped before the deadline