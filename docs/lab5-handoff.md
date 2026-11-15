# Lab 5 Handoff — Deployment & Scaling + Security

Snapshot: **2026-11-14**, prerequisites complete. **The run itself happened on
2026-11-15** — the plan below is kept as what was executed, and it was followed
closely. Outcome: canary observed for 60 minutes at 9:1 (185/15, 134/26, 132/18 over
200/150/150 calls), p95 latency 3.6-9.4 ms against a 200 ms threshold, rollback to
champion 100 % in 96 s (100/100 calls to champion, zero to canary), endpoint deleted
and all counts verified 0. Evidence: `docs/lab5-deployment-output.txt` (sections
0-6 plus 3b), `docs/lab5-teardown-output.txt`, `docs/lab5-deployment-plan.md`,
`docs/lab5-security-assessment.md`. `main` at
`65672b9` before this session's commit. Lab 4 is done and submitted; the
`northstar-cicd` stack is deleted (verified: `describe-stacks` says it does not
exist, `list-pipelines` is empty), so a push to `main` starts no training run.

Lab 5 due **Sat Nov 14, midnight**. Tag is `lab5-submit`.

## Position: prerequisites done

Every prerequisite in the handout is complete and verified against the live API.
Evidence: `docs/lab5-prerequisites.txt`.

| Prereq | State |
| --- | --- |
| 1. A model package exists | 9 versions; **v7, v8, v9 `Approved`**, v1–v6 `PendingManualApproval` |
| 2. Version to deploy is approved | **v8** (champion) and **v9** (canary) both `Approved` — approved during Lab 4's pipeline runs, not re-approved this lab |
| 3. Terraform apply after teardown | applied first try, no `aws_s3_object` refresh failure |
| 4. IAM propagation wait | irrelevant until tomorrow; the statements below have had hours |
| 5. MLEngineer may write data capture | **done** — `S3DataCaptureWrite` (`s3:PutObject`, `s3:AbortMultipartUpload` on `…-data-*/datacapture/*`), policy default version **v3** |
| 6. 7-day capture rule really deletes | **done** — `expire-datacapture` now returns `7 1`, still exactly **5** lifecycle rules so `verify-lab2.sh` stays happy |

Also in the tree, ready for tomorrow:

| File | What it is |
| --- | --- |
| `scripts/teardown-lab5.sh` | the Lab 5 starter kit, byte-identical to `cs401r-lab5-template` (`diff` clean) |
| `deployment/configs/sample.csv` | one header-less row, 11 floats in `FEATURE_COLUMNS` order, from the current `features/` parquet |
| `deployment/configs/endpoint-config-canary.json` | champion 9 / canary 1, both `ml.m5.large`, `DataCaptureConfig` on at 100% |
| `deployment/configs/rollback-alarm.json` | `ModelLatency` **p95**, 3 × 60 s, threshold **200000**, `Unit=Microseconds` |
| `deployment/configs/scalable-target.json`, `scaling-policy.json` | `SageMakerVariantInvocationsPerInstance` @ 1000, 60 s out / 600 s in, target = champion variant |
| `deployment/configs/rollback-action.sh` | `update-endpoint-weights-and-capacities` → champion 100 / canary 0, then waits for `InService` |
| `buildspec.yml` | Task 5 security step: the handout's 3-line `bandit -r models data -lll` block (the old commented block does not parse) |

**Live-verified on 2026-11-14, then removed again:** both `create-model` calls (from
v8 and v9), `create-endpoint-config` from the JSON above, and the three config
shapes against botocore's `ParamValidator`. The endpoint config read back as
champion/canary on `ml.m5.large` at weights 9/1 with capture enabled. All four
objects were then deleted, so the account baseline is **0** endpoints, configs,
models, scalable targets and alarms. Nothing was billed — no endpoint was created.

## Two deviations from the handout, both deliberate

**1. No quota wall — deploy straight onto `ml.m5.large`.** The handout predicts
`L-614B09FD` (`ml.m5.large for endpoint usage`) is **0** on a new account and tells
you to file a request on day one. On this account the AWS **default** is 0 but the
**applied value is 30** (verified 2026-11-14), and `ml.t2.medium` is 50. So:

* there is no waiting period and nothing to request;
* `register-scalable-target` will **succeed**, which earns the auto-scaling item by
  rubric path **(a)** — a real scaling policy in live CLI output — instead of
  path (b), the burstable rejection plus a pending request. Path (b) is not
  creditable here because there is no pending request to show.

Cost of that choice: 2 × `ml.m5.large` = **$0.23/hr**. A full run (create ~7 min,
config update ~4 min, 60-min monitoring window, rollback ~90 s, teardown) is
roughly **$0.35–0.45**. `ml.t2.medium` would halve it but forfeit the scaling
evidence.

**2. Canary is v9, champion is v8.** v8 was Lab 4's champion on the regression gate;
v9 is the build the final green run registered (`commit 2bede516`, feature-job id,
data timestamp, `auc_roc 0.7823`, lift CI [0.0415, 0.0812]). **AUC is identical to
4 decimal places**, so say plainly in the plan that this canary validates the
deployment control and v9's provenance, not a quality gain. Both packages support
`ml.m5.large` (`InferenceSpecification.SupportedRealtimeInferenceInstanceTypes`),
and v8 carries **no** `CustomerMetadataProperties` while v9 carries 17.

## Tomorrow's sequence

Endpoint name **`northstar-churn-prod`**; endpoint config **`northstar-churn-prod-canary`**;
model names **`northstar-churn-champion`** / **`northstar-churn-canary`**. Alarm names
must start with **`northstar-churn-rollback`** (the teardown script and section 3 of
the capture block both look for that prefix). Every command runs from the repo root.

```bash
ROLE=$(aws iam get-role --role-name northstar-dev-MLEngineer --query Role.Arn --output text)
ACCT=$(aws sts get-caller-identity --query Account --output text)

# 1. Models from the two approved packages. NOTE: ProductionVariant has no
#    ModelPackageName field, so the package goes in through ContainerDefinition.
ARN=arn:aws:sagemaker:us-east-1:345594594463:model-package/northstar-churn-models
aws sagemaker create-model --model-name northstar-churn-champion \
  --execution-role-arn "$ROLE" --primary-container "{\"ModelPackageName\":\"$ARN/8\"}"
aws sagemaker create-model --model-name northstar-churn-canary \
  --execution-role-arn "$ROLE" --primary-container "{\"ModelPackageName\":\"$ARN/9\"}"

# 2. Endpoint config + endpoint (~7 minutes to InService)
aws sagemaker create-endpoint-config \
  --cli-input-json file://deployment/configs/endpoint-config-canary.json
aws sagemaker create-endpoint --endpoint-name northstar-churn-prod \
  --endpoint-config-name northstar-churn-prod-canary
aws sagemaker wait endpoint-in-service --endpoint-name northstar-churn-prod

# 3. Auto-scaling (works: m5.large is non-burstable) + rollback alarm
aws application-autoscaling register-scalable-target \
  --cli-input-json file://deployment/configs/scalable-target.json
aws application-autoscaling put-scaling-policy \
  --cli-input-json file://deployment/configs/scaling-policy.json
aws cloudwatch put-metric-alarm \
  --cli-input-json file://deployment/configs/rollback-alarm.json

# 4. Window 1 (sections 0-4) — the handout's capture block, which also re-runs
#    register-scalable-target (harmless: it updates the existing target).
# 5. Smoke-test each variant directly if the weights will not route you there:
aws sagemaker-runtime invoke-endpoint --endpoint-name northstar-churn-prod \
  --content-type text/csv --target-variant canary \
  --body fileb://deployment/configs/sample.csv /tmp/out.json

# 6. Monitoring window: 60 minutes. Section 4's `traffic 200` needs the
#    `cap`/`traffic` helpers pasted from the handout first.
# 7. Window 2: bash deployment/configs/rollback-action.sh   (~90 s), then capture.
# 8. Window 3: bash scripts/teardown-lab5.sh   (writes its own evidence file)
```

Two hard rules from the handout that are easy to break:

* **`bash scripts/teardown-lab5.sh` with no redirect.** It `tee`s to
  `docs/lab5-teardown-output.txt` itself; redirecting gives two writers on one
  file (this bit us in Lab 3).
* **The endpoint bills until deleted.** Rolling the canary to weight 0 stops it
  serving, not billing.

## Docs to write tomorrow (600–900 words for the plan)

`docs/lab5-deployment-plan.md` — 7 sections, must name **who approved** (role, not
a person) **against which metrics** (v9: AUC 0.7823 vs baseline 0.7208, lift CI
excludes zero, precision@top10 0.7167, recall@top10 0.3258), the **48 h → 60 min**
compression and what it trades away, and a rollback threshold that matches
`rollback-alarm.json` **exactly** (p95 `ModelLatency` > 200 ms = 200000 µs, 3 × 60 s).

`docs/lab5-security-assessment.md` — STRIDE (≥ 5 threats, ≥ 3 categories, one row
whose mitigation is an existing Lab 2 role, one row naming a gap the roles do not
close), 7-asset classification (SSE-S3 vs SSE-KMS with a reason each), and the
privacy impact assessment (lawful basis, minimisation, 4-store erasure workflow,
hardest step = the trained model and/or the append-only offline Feature Store).

## Before tagging

```bash
grep -c '^===== ' docs/lab5-deployment-output.txt        # 7 (sections 0-6)
grep '"Threshold"' deployment/configs/rollback-alarm.json # 200000, not 200
wc -w docs/lab5-deployment-plan.md                        # 600-900
grep -c ' OK$' docs/lab5-teardown-output.txt              # 6
bash scripts/check-secrets.sh                             # CLEAN (already clean today)
git tag lab5-submit && git push origin main lab5-submit
```

A push to `main` will show a **red GitHub Actions run** — the trigger workflow
assumes the `northstar-github-actions-trigger` role, which the deleted CI stack
created. Expected and harmless; the tag push does not trigger it.
