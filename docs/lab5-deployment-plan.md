# NorthStar Churn Model — Operational Deployment Plan

Model `northstar-churn-models` v9 beside champion v8 on endpoint
`northstar-churn-prod`. Commands run from the repository root.

## 1. Deployment strategy and rationale

NorthStar scores churn **on demand, one customer at a time**: a retention agent opens
an account mid-call and needs a score in-conversation, and the campaign service
scores accounts as a marketer builds a segment. That is single-record,
low-latency work with unpredictable arrival, so the model runs on a SageMaker
**real-time endpoint** with two variants behind one name — `champion` (v8, weight 9)
and `canary` (v9, weight 1).

A canary beats a direct config swap: both variants share the endpoint, image and
instance type, so the 10% slice exercises the real production path and the
comparison is an observed split. It beats blue/green, which doubles the hourly
footprint to buy an all-or-nothing cutover. Batch Transform cannot answer an
in-conversation request. Cost: 2 × `ml.m5.large` = **$0.23/hour**.

## 2. Pre-deployment checklist

- [ ] **Model approved.** The **ML Platform Lead** (release owner) reviews the
  pipeline evaluation for commit `2bede516` and approves v9 in the registry: AUC
  **0.7823** vs recency baseline **0.7208**, paired-bootstrap 95% CI on the lift
  **[0.0415, 0.0812]** (excludes zero), precision@top10 **0.7167**, recall@top10
  **0.3258**. The fairness check flags a **31.8 pp** per-tier recall gap (Platinum
  has 21 positives) — known, not a blocker. Approval is a human
  decision recorded with `update-model-package`.
- [ ] Endpoint config carries `DataCaptureConfig`; configs are immutable.
- [ ] `northstar-dev-MLEngineer` may write `datacapture/`, else capture fails silently.
- [ ] Alarm and scaling configs exist as code in `deployment/configs/`;
  `sample.csv` holds 11 floats in training order.
- [ ] `bash scripts/check-secrets.sh` prints `CLEAN`.

```bash
ROLE=$(aws iam get-role --role-name northstar-dev-MLEngineer --query Role.Arn --output text)
PKGS=arn:aws:sagemaker:us-east-1:345594594463:model-package/northstar-churn-models
for pair in 8:champion 9:canary; do
  aws sagemaker create-model --model-name "northstar-churn-${pair#*:}" \
    --execution-role-arn "$ROLE" --primary-container "{\"ModelPackageName\":\"$PKGS/${pair%%:*}\"}"
done
aws sagemaker create-endpoint-config --cli-input-json file://deployment/configs/endpoint-config-canary.json
aws sagemaker create-endpoint --endpoint-name northstar-churn-prod \
  --endpoint-config-name northstar-churn-prod-canary
aws sagemaker wait endpoint-in-service --endpoint-name northstar-churn-prod
aws application-autoscaling register-scalable-target --cli-input-json file://deployment/configs/scalable-target.json
aws application-autoscaling put-scaling-policy --cli-input-json file://deployment/configs/scaling-policy.json
aws cloudwatch put-metric-alarm --cli-input-json file://deployment/configs/rollback-alarm.json
```

## 3. Rollback criteria

**Automatic:** alarm `northstar-churn-rollback-model-latency` fires when
`AWS/SageMaker ModelLatency` **p95** for variant `canary` exceeds **200,000
microseconds (200 ms)** for **3 consecutive 1-minute periods**. `ModelLatency` is in
microseconds, so a 200 ms budget is `200000`, not `200`. Healthy p95 is ~3,100-9,400 µs (64 ms in the
first minute while the canary warms up), so noise will not fire it. **Secondary:** any 5xx from a traffic probe, or
`Invocation5XXErrors` above 0 for 5 minutes.

**Who decides:** the on-call **ML Platform Engineer** rolls back without seeking
approval, then notifies the ML Platform Lead and Marketing Ops. Decide from the
alarm state and capture evidence, never the console's resource view.

```bash
bash deployment/configs/rollback-action.sh   # canary -> 0, champion -> 100; ~90 s
```

Rollback stops the canary *serving*, not billing (§7).

## 4. Monitoring window

Production cadence is a **48-hour** canary; this run observes **60 minutes**. 48
hours covers a full diurnal cycle and both traffic peaks, scale-out and scale-in
(the 600 s scale-in cooldown alone needs ~20 minutes of sustained load), container
warm-up, a nightly feature refresh, end-of-month campaign load, and slow quality
regressions visible only as labels mature. Sixty minutes can prove the endpoint
serves, the split is correct, latency and errors are in bounds, and capture lands
in S3 — not diurnal or drift behaviour.

Watched: the `InvokedProductionVariant` split, `ModelLatency` p95, 4xx/5xx errors,
`Invocations` per instance vs the 1000 target, `CurrentInstanceCount`, and objects
landing under `datacapture/`.

**Clean deployment:** no `ALARM` period; p95 ≤ 200 ms; zero 5xx; split within
90/10 ±5 pp over ≥100 calls; capture objects for both variants.

## 5. Stakeholder notifications

| Role | Deployment start | Promotion | Rollback |
| --- | --- | --- | --- |
| ML Platform Lead | package version, window | signed-off metrics | cause and evidence |
| ML Platform Engineer | creates resources | applies weight shift | executes rollback |
| Marketing Ops | 10% may score differently | full cutover, new distribution | no action |
| Customer Service Ops | none | interface unchanged | none |
| Data Platform | capture begins, 7+1-day retention | unchanged | capture until cleanup |
| Security & Privacy | payload capture has begun | retained per schedule | same |
| FinOps | bills hourly from `InService` | footprint unchanged | bills until deleted |

## 6. Post-deployment review

Within **5 business days** of promotion, chaired by the ML Platform Lead with the
on-call engineering, Data Platform and Security & Privacy. The artifact
is a one-page review appended here: observed p95 and errors, the split before and
after the shift, alarm history, capture-retention confirmation, and a decision —
keep, revert, or extend. Inputs are the three capture windows in
`docs/lab5-deployment-output.txt`.

## 7. Resource cleanup

Only one step stops the bill:

1. Apply the final weight decision (rollback, or the promotion shift).
2. `bash scripts/teardown-lab5.sh` deletes scaling policies and deregisters scalable
   targets, deletes `northstar-churn-rollback*` alarms, deletes the **endpoint**
   (the only step that stops hourly billing), then endpoint configs and SageMaker
   models, and stops in-flight transform/processing jobs.
3. The script verifies against the live API: endpoints, configs and scalable
   targets must each read **0**.
4. Capture expires at **7 days**; the versioned bucket deletes the noncurrent
   version **1 day** later.
5. Kept: Model Registry packages (metadata, no charge), IAM roles, lifecycle rules.
