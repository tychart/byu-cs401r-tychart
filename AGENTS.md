# AGENTS.md

Guidance for AI coding agents working in this repository. Read this before your
first command. It is deliberately short on narrative and long on the things that
have actually cost time or money here.

**Last updated: 2026-12-02 (Lab 7 complete and tagged `lab7-submit`: economics and value
measurement, read-only, nothing to tear down. The final all-region sweep is clean.)**

> ## Maintenance directive
>
> **After you finish a task here, before you end the session, update this file.**
> Add what you learned: anything that cost you more than ~10 minutes, any cost or
> billing trap, any AWS/Terraform/IAM behaviour you actually verified, and any
> correction to something this file already gets wrong. Keep entries short and
> specific, and delete anything that stops being true.
>
> A stale instruction file is worse than no instruction file. This document is
> expected to grow with every lab; treat updating it as part of finishing the work,
> not as optional cleanup. See [§10](#10-keep-this-file-current).

---

## 1. What this repo is

Coursework for **CS 401R** (BYU), a fictional retailer "NorthStar" whose ML
platform is built across seven labs. One repository for all labs; each lab extends
the last. **Do not create a new repo per lab.** Current position: **all seven labs
complete.** Lab 6 ran end to end on 2026-11-28 (`lab6-submit`); Lab 7 (economics)
was finished 2026-12-02 (`lab7-submit`) and creates nothing — it is read-only, so
the teardown gate is inherited from Lab 6 and the account has been swept clean
twice since. Labs 1–7 are tagged `lab1-submit` … `lab7-submit`. Read
`docs/lab6-handoff.md` + `docs/lab6-plan.md` for the Lab 6 run sequence, and
`docs/lab7-value-scorecard.md` (§6f below indexes its traps).

```
raw/customers/  ──crawler──▶  Glue catalog  ──transform──▶  processed/  ──features──▶  features/  ──▶  SageMaker Feature Store
   (Lab 2)                                                                                        (Labs 3–6 read this)
```

Lab 3 builds two systems: **Track A**, a churn model (XGBoost on the Feature Store,
read via Athena) and **Track C**, a customer-service agent on Amazon Bedrock
AgentCore. Track B (RAG) is **not** attempted.

Authoritative documents, in reading order:

| Document | What it is |
| --- | --- |
| `instructions/` | The lab specifications (`lab3_instructions_oct_13.md`, Lab 1/2 as HTML) |
| `docs/lab3-plan.md` | **The plan of record** for Lab 3: phases, costs, evidence map, traps |
| `docs/lab3-handoff.md` | Current position + environment facts, written to survive a session boundary |
| `docs/lab3-model-design.md` | Track declaration (already written) and Phase 7 notes |
| `README.md` | Login command at the top; per-lab run instructions |
| `docs/lab1-adr.md`, `docs/lab2-data-contract.md` | Lab 1/2 design decisions and the data contract |
| `docs/lab7-value-scorecard.md` | Lab 7 deliverable: pyramids, unit economics, scorecard, methodology note. Its numbers come from `scripts/lab7_cost_model.py` → `docs/lab7-cost-model.csv` |
| `docs/lab6-plan.md` / `-runbook.md` / `-handoff.md` | Lab 6 monitoring plan, SLOs + runbooks, and how the live run was sequenced |

---

## 2. Non-negotiables

1. **Never commit credentials.** No `.env`, no `terraform.tfvars`, no keys. The
   `.gitignore` already covers `*.tfvars`, `.env`, `*.tfstate`, `.terraform/`.
   Do not weaken it. `bash scripts/check-secrets.sh` scans git history and should
   print `CLEAN`.
2. **Never leave billable resources running.** End every work session with
   `bash scripts/pause-lab3.sh`. See [§4](#4-cost-discipline--this-is-the-biggest-recurring-risk).
3. **Never run `terraform` from the repository root.** Always `-chdir=`. Running it
   from the root creates a stray empty `terraform.tfstate` that confuses later
   sessions (this has happened).
4. **Never create an MLflow *Tracking Server*.** Only `create-mlflow-app`. The
   names differ by one word and the price differs by $0.60/hour. Details in §4.
5. **The TA grades a git tag**, not your working tree: `lab1-submit`, `lab2-submit`,
   `lab3-submit`. Work after a tag does not change that lab's grade. Anything that
   exists only in AWS is invisible to grading until exported into `docs/`.
6. **Persist what matters.** Decisions, cost facts and gotchas belong in this file,
   `docs/lab3-plan.md`, and long-term memory — not only in a chat transcript.

---

## 3. Environment and tooling

### Authentication (easy to get wrong)

`AWS_PROFILE=tf` is exported. The `tf` profile has **no** credentials of its own; it
delegates to the `[default]` login session via `credential_process`.

```bash
aws login --profile default      # correct
aws login                        # WRONG: "Profile 'tf' is already configured with
                                 # Credential Process credentials"
aws sts get-caller-identity      # expect mgt-admin / 345594594463
```

Only `[default]` ever needs re-authenticating (sessions last ~12h). Region is
**us-east-1**, account **345594594463**. Never put `credential_process` on
`[default]`, and never put a `login_session` on `[tf]` — the two conflict.

### Python

Use the repo's `uv` environment, never bare `python` (system Python is 3.14; the
project is 3.12):

```bash
uv run python <script>
uv sync                          # after editing pyproject.toml
```

Pinned and load-bearing: **`sagemaker>=2.200,<3.0.0`** (SDK 3.x *removed* the
`sagemaker.feature_store` package), `xgboost 3.4.1`, `mlflow` **plus**
`sagemaker-mlflow` (the SigV4 auth plugin), `boto3 >= 1.43.57` (needed for
`bedrock-agentcore`'s `invoke_harness`), `pandas 3.0.6`.

`import agent.lambda.handler` is a **`SyntaxError`, not a missing module** —
`lambda` is a reserved word. Lambda zips `handler.py` to the archive root, which is
correct. For local tests use `importlib.util.spec_from_file_location`.

Several repo scripts — `verify-lab2.sh` and `collect-lab3-evidence.sh` among them —
invoke bare `python3` (a system Python with no pandas/pyarrow/mlflow). Run them with
the venv on `PATH`, e.g.
`PATH="$(pwd)/.venv/bin:$PATH" bash scripts/collect-lab3-evidence.sh --track C`, or
they fail in a way that looks like a data or dependency problem rather than the
PATH problem it is.

### Terraform roots — never mix them

| Root | Provider | State key | Purpose |
| --- | --- | --- | --- |
| `infrastructure/environments/dev` | `aws ~> 5.0` | `dev/terraform.tfstate` | VPC, S3, IAM, Glue, Feature Store, SageMaker |
| `infrastructure/environments/agent` | `aws 6.67.0` (exact) | `agent/terraform.tfstate` | Lab 3 Track C: AgentCore |
| `infrastructure/environments/local` | `aws ~> 5.0` | local | LocalStack, `make local-validate` |

AgentCore needs provider 6.x; **no 5.x release has a single `aws_bedrockagentcore_*`
resource**, which is why the agent stack is a separate root. Never add AgentCore
resources to `dev/`.

Remote state: `s3://northstar-tfstate-345594594463`, lock table
`northstar-tfstate-lock` (`PAY_PER_REQUEST`). The backend's `dynamodb_table`
argument is deprecated (warns on every plan) in favour of `use_lockfile`; left
alone deliberately.

---

## 4. Cost discipline — this is the biggest recurring risk

Tyler pays for this account **out of pocket**. There is **no $200 new-account credit
and no promotional credit at all** — verified 2026-10-16, when Cost Explorer reported
`$0.00` for `RECORD_TYPE = Credit` in both the current and previous month. Every cent
of measured spend is Tyler's own money. Do not assume a credit buffer absorbs an
overspend, and never describe a cost as "free because of credits".

**The real alarm is smaller than it looks.** The only budget configured is
`My Monthly Cost Budget` with a **$1.00** limit, and `aws cloudwatch describe-alarms`
returns **no alarms at all** — there is no $10 billing alarm in this account. Spend at
that moment was **$0.4222** MTD (~42% of the $1 budget already gone, all of it
September/early-October NAT hours). On a **paused** stack the forecast is flat, so the
budget will not fire and the steady state is ~$0.01–0.05/month. But headroom is only
~$0.58, so a single `resume-lab3.sh` left running for a day (NAT ≈ $1.20/day) breaches
it. **Cost hygiene is a first-class requirement here, not a nicety.**

Measured idle costs:

| Resource | Idle cost | Note |
| --- | --- | --- |
| **NAT Gateway + its public IPv4** | **~$0.05/hr ≈ $1.20/day** | **~99% of all idle cost in this repo** |
| SageMaker Studio domain | $0 | apps bill ~$0.05/hr **only while running** |
| Studio EFS home | ~$0.30/GB-month | pennies |
| S3 (all prefixes) | ~$0.023/GB-month | cents/month for this dataset |
| Feature Store (standard online store) | storage only | **no hourly idle charge** | verified in Cost Explorer — no Feature Store usage type appeared in a month the feature group was live |
| MLflow **App** | **$0** | serverless, keep it forever |
| **MLflow Tracking Server** | **$0.60/hr** | **the trap** — breaches the whole budget in 17h |
| Secrets Manager secret | $0.40/secret-month | avoided — see §6 |
| AgentCore Identity token vault | **$0** | free when used through AgentCore Runtime |
| AgentCore harness session | ~$0.003/session | memory is billed per session, so keep `idle_session_timeout_seconds = 60` |
| Glue job run | $0.44/DPU-hr (2 DPU min) | ~$0.03–0.10 per pipeline run |
| Athena | $5/TB scanned | a 10k-row query is <$0.001 |
| CodeBuild `BUILD_GENERAL1_MEDIUM` | ~$0.005/min | a full run is ~3-5 min |
| Training job, `ml.g6.2xlarge` spot | ~$0.45/hr billed | measured 59-69 s billable ≈ $0.01/run |
| **Real-time endpoint, `ml.t2.medium`** | **$0.056/hr per instance** | bills from `InService` to delete; weight 0 does **not** stop it |
| **Real-time endpoint, `ml.m5.large`** | **$0.115/hr per instance** | a 2-variant canary is ~$0.23/hr, so a full Lab 5 run is **$0.35-0.45** |

**Pause tooling — use it, don't improvise:**

| Command | Effect |
| --- | --- |
| `scripts/pause-lab3.sh` | NAT off via `-var enable_nat_gateway=false`. Keeps S3, Feature Store, Glue catalog, IAM. ~$0.01/month idle |
| `scripts/pause-lab3-deep.sh` | Real `terraform destroy -target=module.vpc/glue/sagemaker`, keeps S3 + Feature Store + IAM. **Plans first and aborts if a keep module appears** |
| `scripts/resume-lab3.sh` | One `apply`; restores either pause |
| `scripts/teardown-lab2.sh` | Full destroy **including S3**. Only at the very end |

**Verify a pause from the AWS APIs, not from the script's own output.** The script's
"already gone" message reads the Terraform *state*, which is exactly what would be
wrong if a destroy had half-finished. Two checks settle it (run 2026-10-16, before a
48h absence): `aws ec2 describe-nat-gateways` shows the NAT in state **`deleted`**,
`aws ec2 describe-addresses` returns **0** addresses, and
`terraform -chdir=infrastructure/environments/dev plan -var enable_nat_gateway=false`
prints **"No changes"** — that last one is the strongest signal, because it proves the
config, the state and reality all agree.

**Cost Explorer API calls are not free: $0.01 per request.** Auditing spend eight
times on 2026-10-17 cost **$0.08** — about half a NAT-hour and the second-largest
line of that day. At a $1 budget that is not a rounding error. Use one
month-to-date `get-cost-and-usage`, or the free budget API, rather than iterating on
queries; service-level results also lag up to 24 h, so a "missing" Bedrock or
AgentCore line may simply not have posted yet.

A leftover **`blackhole`** route (`0.0.0.0/0 → nat-…` in the private route table) is
the expected residue of a NAT destroy and is **not** a cost. Do not "fix" it; the
resume re-creates the NAT route. Also expected: the SageMaker **Studio domain stays
`InService`** ($0 idle), the **MLflow App** stays `Created` ($0), and the studio
**EFS** stays mounted at ~6 KB (≈$0.000002/month). Those are all deliberately kept.

**One thing that cannot be enumerated on this account:** `aws glue list-dev-endpoints`
and `get-dev-endpoints` both fail with *"operation is currently disabled"*, so Glue dev
endpoints (which bill by the DPU-hour) cannot be positively listed. None are in
Terraform state and none have been created, but the check itself is unavailable —
confirm via Cost Explorer instead.

**`pause-lab3.sh` and the Elastic IP.** Destroying the NAT Gateway also reaps its
ENI, and the EIP `ReleaseAddress` that follows can fail with
`InvalidNetworkInterfaceID.NotFound`. The error is transient, but it aborts the
apply *after* the NAT is already gone; the old NAT-only guard then exited 0 on the
next run and stranded a detached Elastic IP billing ~$0.005/hr with no symptom. The
script now checks NAT **and** EIP in its guard and retries the apply up to 5 times.

**Track A needs no NAT resume.** Training runs locally, and Athena, the MLflow App
and Model Registry are all service APIs — verified 2026-10-16, when the graded run
queried the offline store, logged three MLflow runs and registered a model package
with the NAT destroyed. Only Glue jobs and Studio apps need private-subnet egress,
and the data is already built. Track A work therefore costs storage cents.

**Track C needs no NAT resume either — verified 2026-10-17.** The AgentCore stack
was created, updated five times and evaluated twice with the dev NAT destroyed. The
harness runs `network_mode = "PUBLIC"`, the tools Lambda is outside the VPC, the
LiteLLM proxy is public, and `terraform` talks to public AWS endpoints. Nothing in
Track C touches the private subnet, so the whole lab runs paused.

**Track C measured cost:** ~**$0.025 per full 6-scenario pass**, and roughly 90% of
that is AgentCore session runtime at the 60 s idle timeout, not model tokens
($0.005/run). Six passes totalled $0.1496. Raising `max_tokens` costs nothing when
unused; lowering the idle timeout is the only lever that matters.

**Why the keep-set is what it is:** destroying `module.feature_store` deletes the
offline-store Glue table and breaks the Task 1 Athena query, forcing a re-ingest.
The S3 Parquet survives, but the catalog entry does not. Recomputing the Glue
pipeline costs ~$0.03–0.10 and 5–10 minutes; caching the data costs ~0.2¢/month. So
**keeping the data is the cheap option.**

**Verified Terraform semantics** (do not re-derive): `terraform destroy -target=X`
destroys X **plus its dependents** and **spares its dependencies**. That is what
makes the keep-set safe, and it is why the pause script can use `-target` at all.

---

## 5. Teardown traps (all of these have actually bitten)

`terraform destroy` **does not** fully tear down this stack. Six things are created
outside Terraform's state and are left behind; `scripts/teardown-lab2.sh` exists for
exactly these:

1. **Glue ENIs** — orphaned in the private subnet after job runs; they pin the subnet
   and security group and make `destroy` hang ~10 min per ENI. Removed *before* destroy.
2. **SageMaker EFS** — Studio creates a filesystem Terraform never sees. **It keeps
   billing** and its mount target blocks the subnet.
3. **SageMaker NFS security groups** — two auto-created SGs block VPC deletion.
4. **S3 object versions** — the bucket is versioned, so it cannot be deleted while
   non-empty. Empty all versions *and* delete markers first.
5. **Feature Store catalog** — the `sagemaker_featurestore` Glue database is created
   by the service, not Terraform.
6. **SageMaker lineage** — contexts and artifacts survive `DeleteFeatureGroup` and
   refuse to delete until their associations are unwound.

Also: the AgentCore harness takes ~5 minutes to delete, and AWS creates its runtime
log group itself (Terraform misses it) — it has no retention limit and holds full
customer conversations.

**`teardown-lab3.sh` writes its own evidence file.** Its verification block is piped
to `tee docs/lab3-teardown-output.txt`, so
`bash scripts/teardown-lab3.sh > docs/lab3-teardown-output.txt` gives **two writers
on one file**: the outer redirect truncates, `tee` truncates again, and the result is
a garbled report that starts halfway through the checks (this happened 2026-10-17).
Run it with **no redirect**; the file appears on its own. Re-running it is safe and
idempotent — `terraform destroy` reports `0 destroyed` the second time.

**A failed AWS call is a FAILED check, never "OK".** An early version of the teardown
script treated an errored AWS call as "zero resources found" and produced a
clean-looking report that had verified nothing. Keep that behaviour.

---

## 6. AWS / IAM / model gotchas

- **Least-privilege is split on purpose.** The `MLEngineer` role may read
  `features/`/`artifacts/` but **not write `raw/` or `processed/`** — writing to
  those is denied by omission, so the ingested source of truth stays auditable. The
  two S3 statements are separate because `ListBucket` is bucket-level while object
  actions are prefix-scoped; a trailing `*` on one statement would silently hand
  over the other's access.
- **IAM action names are not guessable.** `sagemaker:RegisterModel` is **not** a real
  action (the real one is `sagemaker:CreateModelPackage`) and was a silent no-op for
  a whole lab. When writing a policy, verify the action exists in the service
  authorization reference. `sagemaker:CreateModelPackageGroup` was missing from the
  MLEngineer policy and was added 2026-10-16 (with `DescribeModelPackageGroup`) —
  harmless while training runs under the student's own credentials, but it would
  have failed Lab 4's pipeline with `AccessDenied` creating the registry group.
- **Policy/role changes take up to ~60s to propagate** to AgentCore. If an apply or a
  call fails with `AccessDenied` immediately after you added the permission it names,
  wait a minute before changing anything else.
- **AgentCore harness model IDs.** Claude 4.5+ cannot be invoked by bare model ID and
  needs the `us.` cross-region inference profile; Claude 3 Haiku is `LEGACY`. The
  non-Claude Bedrock models used here (`openai.gpt-oss-20b-1:0`, `qwen.*`,
  `ministral-*`) have **no** inference profile and are invoked by bare model ID.
- **`apiKeyArn` for the harness is an AgentCore Identity *token-vault* ARN**, not a
  Secrets Manager ARN: `arn:aws:bedrock-agentcore:<region>:<acct>:token-vault/default/apikeycredentialprovider/<name>`.
  A Secrets Manager ARN is rejected. The Terraform resource is
  `aws_bedrockagentcore_api_key_credential_provider`; the provider block is
  `litellm_model_config` (**lowercase, one underscore after "litellm"**).
- **Write-only arguments are the fix for secrets in Terraform state.** `api_key_wo`
  is sent to AWS and never persisted — `terraform state show` prints
  `(write-only attribute)`. But the provider requires it on **every** operation
  including `destroy`, so it lives in the gitignored `terraform.tfvars`, not a shell
  variable.
- **Run the Athena query under your own credentials, not `MLEngineer`.** That role has
  no Athena, Glue catalog or Feature Store permissions by design.
- **`liteLlmModelConfig.modelId` must be provider-prefixed.** Use
  `litellm_proxy/deepseek-flash`, not the bare `deepseek-flash` from `GET /v1/models`.
  The harness calls `litellm.completion()` internally and LiteLLM refuses to guess a
  provider, so a bare ID fails on the **first invocation** with
  `litellm.BadRequestError: LLM Provider NOT provided` — apply succeeds, nothing
  catches it until a scenario runs. `openai/<model>` is the equivalent prefix for a
  plain OpenAI-compatible endpoint.
- **The gateway execution role needs three AgentCore permissions,** not one:
  `GetPolicyEngine` on the policy-engine ARN, plus `AuthorizeAction` and
  `PartiallyAuthorizeActions` on **both** the policy-engine and gateway ARNs
  (`policy-permissions.html`). `CreateGateway` validates the role before creating
  anything and names only **one** missing action per attempt, after ~2.5 min of
  waiting. Add all three at once. The harness role separately needs
  `bedrock-agentcore:InvokeGateway` on the gateway ARN or every tool load returns
  403.
- **`max_tokens = 1024` is too small for a reasoning model.** deepseek-flash emits
  its analysis as reasoning tokens; TC-003 ended the turn with `runtimeClientError:
  Model stopped generating due to maximum token limit`. That arrives as an exception
  while iterating the event stream, so an unguarded client aborts the entire
  evaluation instead of failing one scenario. `harness_client.py` now catches it and
  records `stop_reason = "error: …"`; the ceiling is 4096.
- **A required tool argument the customer never supplies blocks the tool call.**
  `escalate_to_human` required `customer_id`, so the model narrated an escalation in
  prose instead of calling it — and the harness's prose fallback still scored PASS.
  `customer_id` is now optional in `tool_definitions.json` (the handler already
  defaults to `UNKNOWN`). Check required arguments against the conversations you
  actually expect.
- **Temporal (session-aware) policies are unusable through a harness today.** They
  need a caller-generated `x-amzn-bedrock-agentcore-policy-session-id` header, and
  `InvokeHarness` / `HarnessAgentCoreGatewayConfig` expose no policy-session field
  (verified botocore 1.43.114). Adding one to the engine without that header makes
  every tool call fail validation. The gateway role would also need
  `GetWorkloadAccessToken`. That is why the split-credit hole is documented rather
  than fixed.
- **`harness_client.py` ships with Anthropic Haiku prices.** They are now
  env-overridable (`AGENT_COST_INPUT_PER_1M` / `AGENT_COST_OUTPUT_PER_1M`) and default
  to deepseek-flash's $0.14/$0.28. Reporting Haiku prices against a deepseek run
  would be a wrong number, not a rounding error.

---

## 6b. Lab 4 CI/CD pipeline (2026-10-30)

- **Applied spot training quota WAS 0 for every CPU type; fixed 2026-10-30.**
  `get-service-quota L-29688C85` read 0 while `get-aws-default-service-quota`
  read 4, and every CPU training type was 0 (only GPU families had 1). The
  quota-increase request was **approved** the same day: applied `L-29688C85` is
  now **4**, request `CASE_CLOSED`, and a forced `ml.m5.large` spot run trained
  and registered v7 (55 s billable). Do not re-derive this; if a future account
  resets, the ladder still covers it.
- **`scripts/run_sagemaker_pipeline.sh` is the training ladder.** It tries
  `ml.m5.large` first (now the working, cheapest rung), then GPU types, and falls
  through only on a quota/capacity failure. GPU fallback is kept as capacity
  insurance. A 0-quota failure happens inside `CreateTrainingJob`, so **no
  training job exists** — inspect the *step* `FailureReason`, not a training
  job. Verified live: m5 quota failure → g6.2xlarge trained + registered (v4-v6);
  g5.xlarge ICE → stopped after 60 s → g6.2xlarge; after quota approval,
  m5.large → v7.
- **S3A writes a bucket-root `features_$folder$` marker.** Re-running the feature
  job failed with `AccessDenied` on `s3://.../features_$folder$` after computing
  every feature (old data survives; the write aborts first). The DataEngineer
  policy now grants exactly `processed_$folder$`/`features_$folder$`; the
  prefix-scoped grants still exclude everything else.
- **CodeConnections' GitHub webhook does not deliver pushes on this account.**
  V2 `Triggers` was configured and echoed by `get-pipeline`, the connection reads
  AVAILABLE, manual runs download the repo — but two pushes produced zero
  executions. Change detection is `.github/workflows/trigger-pipeline.yml` →
  `StartPipelineExecution` over GitHub OIDC (role `northstar-github-actions-trigger`
  in `pipeline.yaml`, no stored keys).
- **GitHub OIDC `sub` is immutable for repos created after 2026-07-15:**
  `repo:owner@<id>/repo@<id>:ref:refs/heads/main`. A name-only trust policy fails
  with `Not authorized to perform sts:AssumeRoleWithWebIdentity`. Accept both
  patterns.
- **The CloudFormation `Triggers` property is `ProviderType`, not `Provider`.**
  The wrong key fails changeset creation with only
  `AWS::EarlyValidation::PropertyValidation` and no detail.
- **A colon-space in an unquoted buildspec `echo` breaks the whole buildspec**
  (`YAML_FILE_ERROR` at `DOWNLOAD_SOURCE`, which looks like a source problem).
- **`pytest` is not in the repo venv** (CI installs it from `requirements.txt`):
  `uv pip install pytest` before running locally.
- **The starter kit is fully integrated** (commit `fd47731`, 2026-10-30).
  `tests/`, `pytest.ini`, `requirements.txt`, `models/churn/{pipeline_definition,train_sagemaker}.py`
  are byte-identical to `cs401r-lab4-template-main`; `models/churn/churn_model.py` is
  the filled-in Lab 3 model, and `buildspec.yml`/`pipeline.yaml` are supersets
  (instance ladder, GitHub OIDC trigger, no `DetectChanges` webhook). If the zip is
  re-downloaded, diff before copying: overwriting those four files would silently
  revert the account-specific fixes.
- **The CodeBuild role has `AmazonS3FullAccess` attached out-of-band.**
  `pipeline.yaml` grants only the artifacts bucket, yet `pre_build` copies from
  `northstar-dev-data-*` and worked (verified in the 2026-10-31 build log).
  Re-deploying the stack from the template alone would fail `pre_build` with
  `AccessDenied` on the first `aws s3 cp`. Add the data-bucket statement before
  trusting a fresh deploy.
- **Position (2026-10-31): all four tasks written, nothing left but teardown, tag, push.**
  Evidence is regenerated against the **final green run `2bede51`** (build
  `3580a032`): 76 tests, `[pipeline] registered: …/northstar-churn-models/9`.
  Registry: **v7/v8/v9 `Approved`** (v8 was the champion the final green log's
  regression test compared against). Failure demo: `037a947` failed at
  `PRE_BUILD`, alarm `OK → ALARM → OK`, `lab4-failure-demo.txt` has all three
  snapshots. Evidence is committed in `66589f1` but **not pushed** — a docs-only
  push starts another training run; push only after the CI stack is deleted.
- **`codepipeline put-approval-result --result` shorthand splits on commas.**
  `--result "summary=a, b,status=Approved"` fails with `Invalid type for
  parameter result.summary … value: ['a','b']`. Pass JSON instead:
  `--result '{"summary": "text, with commas", "status": "Approved"}'`.
  The token comes from `get-pipeline-state` → `ManualApproval` action
  `latestExecution.token`; it is absent from `get-pipeline-execution`'s response.
- **The failure alarm lands ~90 s after the build ends** (300 s period, 1
  datapoint), so a build that just failed still reads `OK`. Poll it; do not
  snapshot immediately.
- **A deliberate failing test must go inside `test_data.py`/`test_features.py`/
  `test_model.py`/`test_fairness.py`.** `buildspec.yml` names those four, so a new
  `tests/test_x.py` is never executed and the build goes green — a failure demo
  that demonstrates nothing.
- **The Task 4 maturity ladder is not in this repo.** `lab_4_oct_31.md` says
  "the Level 0–4 maturity model from the chapter", and the chapter is external —
  so `docs/lab4-xops-assessment.md` states the ladder it is assessing against in
  one line. Do not silently assume a numbering.
- **Verify cited paths mechanically before tagging.** Task 4's rubric opens every
  path the assessment cites. Extract backticked tokens from the doc and `test -e`
  each; eyeballing 30 paths missed nothing here but only because they were checked
  twice. Watch for extractor artifacts: CloudWatch namespace names
  (`NorthStar/Model`) and S3 prefixes (`features/`) are not repo paths, and
  stripping leading dots turns `.github/workflows/x.yml` into a false miss.
- **Pushing `main` after the CI stack is deleted shows a RED GitHub Actions run.**
  `.github/workflows/trigger-pipeline.yml` assumes
  `northstar-github-actions-trigger` through GitHub OIDC, and that role is created
  by `northstar-cicd`, so the push after teardown fails at
  `configure-aws-credentials`. Expected and harmless — the role is gone on
  purpose. A **tag** push does not trigger it (the workflow filters on
  `branches: [main]`). If CI is needed again, redeploy the stack, which recreates
  the role.
- **The build needs `data/feature_engineering.py`; it existed only from `929d388`.**
  Every build before that failed at `pre_build` on `tests/test_features.py`
  (`ModuleNotFoundError: data.feature_engineering`). That red period is why the
  Task 2 failure demo needs a green run *first* — the alarm notifies on a state
  change, and it is now `OK`, so it can be seen going to `ALARM` and back.

## 6c. Lab 5 deployment (2026-11-14)

- **The handout's quota wall does not exist on this account.** `L-614B09FD`
  (`ml.m5.large for endpoint usage`) has an AWS **default of 0** but an **applied
  value of 30**, and `ml.t2.medium` is 50. So there is nothing to request and no
  waiting period. Deploying on `ml.m5.large` makes `register-scalable-target`
  succeed, which earns Lab 5's auto-scaling item by rubric path **(a)**. Path (b)
  — the burstable rejection plus a pending quota request — is **not creditable
  here**, because there is no pending request to show. Verified before deploying.
- **`ProductionVariant` has no `ModelPackageName` field** (botocore 1.43.114, live
  `CreateEndpointConfig`). A Model Registry package goes in through
  `CreateModel --primary-container '{"ModelPackageName":"<arn>"}'`, and
  `describe-model` then reports `Image`/`ModelDataUrl` as **null** — they resolve at
  endpoint creation. Both models and the canary endpoint config were created and
  deleted live to prove this; nothing was billed.
- **Endpoint configs are immutable and `DataCaptureConfig` can only be set at
  create time**, so the capture switch must be in
  `deployment/configs/endpoint-config-canary.json` from the first deploy.
- **Validate the `deployment/configs/*.json` files offline with botocore** before
  spending live-endpoint minutes: `ParamValidator().validate(params,
  op.input_shape)` plus an unknown-key diff catches typos that AWS only reports
  after a round trip.
- **`ModelLatency` units:** the alarm is p95 with `Threshold: 200000` and
  `Unit: "Microseconds"`; the `--query` in the handout's section 3 reads
  `ExtendedStatistic`, so the alarm must use `ExtendedStatistic: "p95"`, not
  `Statistic`.
- **Two Elastic IPs in this account are `ServiceManaged: alb`** and belong to
  `jwt-pizza-service` (another project, not this repo). They are not idle EIPs and
  must not be released. The Lab 1-2 NAT is gone: 0 NAT gateways, 0 addresses from
  our Terraform, state has no `aws_eip.nat`.
- **`aws login`'s device flow expires in a few minutes.** Launching it from a
  background terminal is useless: the browser prompt is only announced when the
  agent's turn ends, by which time the pending authorization is dead. Have Tyler
  run `aws login --profile default` in his own terminal and say when it is done.
- **Lab 5 teardown evidence must come from the real teardown.**
  `scripts/teardown-lab5.sh` `tee`s `docs/lab5-teardown-output.txt` itself, so
  never redirect it, and do not run it early "to test" — a clean run with nothing
  deployed would overwrite the graded file with evidence that proves nothing.
- **Measured Lab 5 run, 2026-11-15 01:00–02:03Z.** Endpoint `InService` in **3.6 min**
  (the handout says ~7); rollback took **96 s**; observed splits **185/15**, 134/26,
  132/18 at 9:1 and **100/0** after rollback over 100 calls. Canary p95 `ModelLatency`
  was **3,614–9,444 µs** in steady state and **64,384 µs** in the first minute
  (container warm-up), so the 200 ms threshold sits ~21× above the worst observed
  minute. Total spend ≈ **$0.24** (2 × `ml.m5.large` × 62 min).
- **A new CloudWatch alarm keeps its creation-time `StateReason` forever if its state
  never changes again.** An alarm created before any traffic records "no datapoints
  were received for 3 periods … treated as [NonBreaching]" and stays `OK` with that
  reason, which reads like a broken alarm in evidence. Recreating it once traffic has
  flowed gives a reason that names the datapoints it evaluated. The alarm was
  correct both times; only the evidence improved.
- **`ModelLatency` is published under several dimension sets**: `EndpointName` +
  `VariantName`, that plus `EndpointConfigName`, plus `InstanceId`, and plus
  `AvailabilityZone`/`Region`/`InstanceType`. The two-dimension form **does** carry
  data (verified with `get-metric-statistics`), so an alarm on `EndpointName` +
  `VariantName` works — do **not** add `EndpointConfigName`, or the alarm breaks on
  the next endpoint-config revision.
- **Deregistering the scalable target deletes the `TargetTracking-*` alarms**, and
  `teardown-lab5.sh` cleared endpoint, configs, models, alarms and target in one pass
  with all six verification lines `OK`. `ml.t2.medium` endpoint quota is **50** here
  too, so the burstable path was available — and still un-scalable.

## 6d. Lab 6 starter kit (2026-11-28)

- **The kit came from** `https://github.com/byu-cs401r4-f26/cs401r-lab6-template`
(master, shallow clone). This is the post-2026-11-18-evening-update version:
`run_evidently_job.py` uploads the analysis script under `monitoring/code/<job>/`
(the only prefix `ModelMonitorExecution` can read), `evidently_drift.py` drops
byte-identical capture payloads (the `canary_deploy_realtime.py` smoke traffic
produced false KS drift), and the kit does **not** ship `deployment/configs/sample.csv`
— it reads the Lab 5 file, which we verified untouched.
- **Deliberately not taken from the kit**: its `.gitignore` is a strict subset of
ours (no merge needed), and its `README.md` is a 2-line stub that would clobber the
repo README.
- **Current state after integration (2026-11-28)**: endpoint is **down** (Lab 5
teardown). The `ModelMonitorExecution` role + policy + attachment are **applied
and verified live** (role `northstar-dev-ModelMonitorExecution`); the
`PutMetricData` grants (MLEngineer namespace `/aws/sagemaker/Endpoints`,
DataEngineer namespace `Glue`) are applied — policy versions are now MLEngineer
v4, DataEngineer v3. No alarms, no drift jobs yet. The lab must be done in one
focused session with the endpoint up (Lab 6 is the most expensive lab in the
course: ~$0.115/hr on `2 × ml.t2.medium`; see the handout's cost table).
- **`aws sagemaker list-model-packages` with no group argument returns empty** even
when the group has packages (verified 2026-11-28 — `northstar-churn-models` holds
9 packages, of which v7/v8/v9 are `Approved`). Always pass
`--model-package-group-name northstar-churn-models` (boto3 parameter
`ModelPackageGroupName`; `ModelPackageGroupArn` is not accepted).
- **Processing quota `ml.t3.medium` (`L-0CE343FE`) is 10 here**, not the 4 in the
handout's reference account — the "no quota at all" narrative is unchanged, but
the number is different.
- **Pushing `main` is safe**: the `northstar-cicd` stack was deleted at the end of
Lab 4, so the GitHub Actions trigger fails fast (red run, expected and harmless —
`northstar-github-actions-trigger` no longer exists).
- **AWS session verified working 2026-11-28** under `AWS_PROFILE=tf` (account
`345594594463`, `us-east-1`); sessions last ~12h, so re-login may be needed at
the start of the live session (Tyler runs `aws login --profile default` in his
own terminal — the device flow expires in minutes).
- **Do not create the `lab6-submit` tag until the end of the lab**: the tag marks
the final commit with all evidence, and the endpoint must be deleted before then.

## 6e. Lab 6 monitoring (2026-11-28, complete)

- **Lab 6 finished, tagged `lab6-submit`.** Endpoint `northstar-churn-prod`
  (v9, 2×`ml.t2.medium`, capture 100%) ran ~4 h; the champion capture holds
  **1,295 records but only 589 distinct payloads** (706 duplicates, 286 of them
  copies of `sample.csv` from the split check — the "181" earlier written here
  was wrong), so `load_capture` kept 589; drift job `nsc-evidently-1795896397`
  completed with **0 violations** (capture built from the same features as the
  baseline — "zero violations is a pass", fabricated drift would not be); 8
  `northstar*` alarms created then deleted; `NorthStar-AI-Platform` dashboard
  exported and kept (free); evidence windows 1+2 in
  `docs/lab6-monitoring-output.txt` (12 sections, window 2 all zeros); teardown
  output ends `TEARDOWN COMPLETE`.
- **Every captured row is an exact baseline row** (verified 2026-11-28: all 589
  distinct payloads match a `baseline.csv` row). Zero violations is therefore
  mathematically guaranteed, which is why `monitoring/verify_drift_direction.py`
  exists: it runs the real module on clean vs mean-shifted data and proves the
  detector fires (0 vs 5 violations). Evidence in
  `docs/lab6-drift-sanity-check.txt`. Run it in a separate env — see the pandas
  note below.
- **The pipeline dashboard widget was bound to a nonexistent metric.** Glue job
  metrics live in the **`Glue`** namespace, are named
  `glue.driver.aggregate.numFailedTasks`/`numCompletedTasks`, and only appear when
  the job has `--enable-metrics true`; the original widget used `AWS/Glue` +
  bare `numFailedTasks` (that namespace has only `ResourceUsage`) and the jobs
  never set `--enable-metrics`. Fixed 2026-11-28: both Glue jobs now set
  `--enable-metrics`, the widget is rebound, and the dashboard was re-PUT (free).
  It populates on the next Glue run; `AWS/Glue ResourceUsage` is *not* a
  substitute (DPU usage, not success/failure).
- **`aws_cloudwatch_metric_alarm.endpoint_down` must be `LessThanThreshold` 1,
  not `GreaterThanThreshold` 0.** `EndpointUp` is 1 while serving, so `> 0`
  fires while healthy and stays silent while down. `alerts.tf` had the inverted
  form (the live alarm from `create_alerts.py` was correct); fixed 2026-11-28.
- **The repo venv's `pandas 3.0.6` is incompatible with `evidently 0.7.21`**
  (Evidently imports `pandas.core.dtypes.common.infer_dtype_from_object`, removed
  in pandas 3). The processing container resolves pandas 2.x, so the job works;
  to run `monitoring/evidently_drift.py` or the sanity check locally, make a
  throwaway env: `uv venv /tmp/ev && uv pip install --python
  /tmp/ev/bin/python 'evidently==0.7.21' 'pandas<3'`.
- **`docs/lab6-mlflow-runs.txt` is produced by `monitoring/log_drift_to_mlflow.py`**
  (run from the laptop; the MLflow App ARN is the tracking URI because
  `sagemaker-mlflow` handles SigV4). The sklearn container does not ship mlflow,
  so the job cannot log it itself.
- **Measured cost ≈ $0.45**: endpoint ~4 h × $0.112/hr plus the ~2 min
  `ml.t3.medium` drift job (≈$0.002). Alarms are ~$0.001/hr while up.
- **The cached Terraform AWS provider (5.100.0) registers no EventBridge
  resources at all** — verified 2026-11-28 by grepping the provider binary
  (no `aws_eventbridge_rule`, `aws_eventbridge_event_bus`, or any other
  `aws_eventbridge_*` string) and by `terraform validate` rejecting
  `aws_eventbridge_rule`. The Glue-failure alert in Task 3 is therefore
  spec-doc only (`monitoring/alerts/README.md`); do not add an
  `aws_eventbridge_rule` resource to `alerts.tf` — it fails validation here.
- `drift_direction()` semantics: PSI drifts when `value > threshold`, KS drifts
  when `value < threshold` (KS is a p-value). A single `value > threshold`
  loop inverts KS and reports no drift on maximally drifted data — the most
  dangerous defect in the lab; the job exited 0 either way.

## 6f. Lab 7 economics (2026-12-02, complete)

- **The whole lab is read-only and costs ~$0.05.** `scripts/pull-lab7-rate-card.sh`
  (free) writes `docs/lab7-rate-card.txt`; `scripts/lab7_cost_model.py` regenerates
  `docs/lab7-cost-model.csv` and prints every total the write-up quotes. If a number
  in `docs/lab7-value-scorecard.md` disagrees with the script, the script is right.
- **Cost Explorer answered the central question by refusing to.** November 2026
  NorthStar usage billed **$0.638 total**, and `UnblendedCost` for 8 CloudWatch
  alarms + 12 custom metrics + Feature Store storage was **$0.0000** — the free
  tier (10 alarms, 10 metrics) absorbed it. Evidence:
  `docs/lab7-evidence/ce-nov-2026-usage-and-cost.json`. Do not "correct" a $0.00 CE
  line by reasoning; read `usage_quantity` and apply the rate card.
- **Filter the Price List API on `usagetype`, never `productFamily`.**
  `productFamily=Machine Learning` returns Augmented-AI/MTurk task prices;
  `productFamily=Storage` returns S3 Tables and Vectors. `usagetype` is the exact
  billed dimension. **One usage type can return many tiers and the API does not
  say which is yours**: `CW:MetricMonitorUsage` returns $0.30 / $0.10 / $0.05 /
  $0.02, `TimedStorage-ByteHrs` returns three S3 tiers. Read `description`.
- **Bedrock's price list now carries DeepSeek v3.2 output-token prices**
  (`USE1-deepseek.v3.2-input-tokens` $0.00062/1K, `-output-tokens` $0.00185/1K) —
  newer than the handout's 2026-08-01 "no output prices" note. Irrelevant to our
  bill anyway: the agent calls the LiteLLM proxy (`deepseek-flash`, $0.14/$0.28
  per M), not Bedrock.
- **Glue per-pass DPU must come from job runs, not from monthly CE totals.**
  Measured: transform `jr_3e6ad485…` 2 DPU × 126 s = 252 DPU-s; feature engineer
  `jr_09726a57…` 2 DPU × 216 s = 432 DPU-s (and a FAILED run, 121 s = 242 DPU-s —
  failures bill). CE reports 0.5922 ETL DPU-hr for October, which is **2.3× the
  0.2572 DPU-hr those four visible runs account for**; Glue purges old run history,
  so a month total cannot be decomposed. Use job runs for per-pass, CE only as a
  cross-check.
- **The crawler's measured runtime is a lie about its cost.**
  `northstar-dev-raw-crawler` reports `LastRuntimeSeconds = 70.79`, but CE bills
  0.161945 DPU-hr ≈ **the 10-minute minimum**. So do not scale crawler cost with
  data volume — hold it flat per run. (Also: the crawler is
  `northstar-dev-raw-crawler`, not `-customers-crawler`; guessing the name gives
  `EntityNotFoundException`.)
- **Scale factor, derived once:** lab dataset 157,627 rows / 9,999 customers over
  15 months = **12.61 tx/customer/yr**; carried to 2.1M customers → 26.5M tx/yr and
  **×210**. Customer-count and transaction-volume scaling agree to 0.1%, which is
  the check that it is not a fudge.
- **The case contradicts itself on scoring cadence, and it changes the answer.**
  `docs/lab1-adr.md` (case) says the churn model scores **weekly**; Lab 7's task 2b
  says **daily**. Per-1,000-prediction cost is $0.0099 daily vs **$0.0176 weekly**.
  Say which you modelled; a reviewer who checks the ADR will notice.
- **`teardown-lab6.sh` overwrites `docs/lab6-teardown-output.txt`** — which is
  committed Lab 6 evidence ending `TEARDOWN COMPLETE`. To run the Lab 7 sweep
  without losing it: `cp` it to `/tmp` first, run the script (no redirect — it
  `tee`s itself), copy the new report to `docs/lab7-final-sweep.txt`, then restore
  the Lab 6 file. Verified 2026-12-02: identical content when nothing is left.
- **The two us-east-1 Elastic IPs are not ours.** `35.168.40.234` and
  `44.209.123.120` are **associated** `ServiceManaged: alb` addresses fronting
  `jwt-pizza-service` (another project in this account). The Lab 7 gate is "no
  *unattached* EIPs" — there are none. Releasing these breaks another service.
- **Retention-benchmark numbers worth reusing** (vendor-reported, cited with dates
  in §3 of the scorecard): top-decile save rate ≈18.4%, cancellation-flow save
  rates 17–21%, proactive pre-churn intervention ≈11%, proactive outreach lift
  2.3–3.4 pp. Every plausible value is 3–6× below what the 18%→14% target needs.

## 7. Data-engineering invariants
- **`features/customers/` is overwritten, the Feature Store is appended.** The
  Glue job writes the parquet with `.mode("overwrite")`, so re-running it
  replaces the prefix (2 part files, 9,999 rows, measured 2026-10-31) rather than
  duplicating rows. Only the *offline store table* is append-only and needs the
  `ROW_NUMBER()` dedupe. Re-running the feature job to refresh `event_time` is
  therefore safe and does not need a re-ingest of anything.
- **`data/feature_engineering.py` is a hand-ported pandas copy of the Glue job,
  and parity is enforced by a test.** `tests/test_data.py::TestTemporalSplit`
  recomputes the time-sensitive columns from `processed/` and asserts they equal
  what `features/` contains. Exact for recency/tenure/frequencies; 1e-4 tolerance
  for the mean-derived columns, because Spark's `F.round` is HALF_UP and pandas'
  is half-to-even, and about 1.3% of rows sit on an exact 4-decimal tie where the
  two engines' float accumulation lands on opposite sides. That tie is
  unresolvable — do not "fix" it by clamping.
- **A strong leakage control:** recompute recency to `SNAPSHOT` instead of the
  cutoff and compare. On the 2026-10-30 feature set it changes 9,874 of 9,999
  customers, and because churners bought nothing in the 90-day holdout their
  recency shifts by **exactly -90 days** while retainers shift 0.68 days on
  average. One leaked feature would separate the classes almost perfectly.
  Feeding full history to `compute_recency_features` does *not* simulate leakage
  — the function applies the cutoff itself.
- **The temporal split is not the train/test split.** Every feature is computed from
  purchases **≤ T** (`T = 2026-04-01`); `churn_label` comes only from the outcome
  window `(T, 2026-06-30]`. Anything derived from post-`T` data is leakage.
- **The offline store is append-only and soft-deleting.** Re-running the feature job
  writes a *second* row per customer. Always dedupe with
  `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY event_time DESC, write_time DESC)`
  and exclude `is_deleted`. Filtering on a global `MAX(write_time)` keeps only the
  customers written in the final microsecond.
- **`ORDER BY customer_id` in the Athena query is load-bearing.** Athena parallelises
  the scan and returns rows in nondeterministic order, so `train_test_split(random_state=42)`
  produces a *different split and different metrics* on identical data. Measured: AUC
  ranged 0.7276–0.7431 across four runs without it.
- **`event_time` is `Fractional` (epoch seconds), not an ISO string.** Comparing it to
  `'2026-04-01'` fails with `TYPE_MISMATCH`.
- **The offline-store Glue table needs no `MSCK REPAIR`.** It has no `PartitionKeys`
  and no partition projection (`get-partitions` returns `[]`), yet Athena reads the
  `year=/month=/day=/hour=` Parquet correctly — verified `SELECT count(*)` = 9999 on
  2026-10-16. The empty partition list is expected; do not "fix" it.
- **The training script's default date bounds are `2026-01-01`..`2027-01-01`, on
  purpose.** `event_time` is the Glue job's wall-clock time, so the offline-store
  partition is the *ingest* day, not the feature cutoff `T`. Passing the Lab 2
  window (`2026-04-01`..`2026-06-30`) as the bounds matches zero rows.
- **`churn_risk_score` is a pure recency heuristic** and doubles as the baseline to
  beat. Excluded from the feature list by default; if included, report metrics with
  and without it.
- **Every slice metric needs `n` and the positive count beside it.** A slice with ~2
  positives produces an AUC that swings 0.0→1.0 on the shuffle alone, and a
  confident conclusion drawn from it is how a careful-looking analysis ends up
  backwards.
- The XGBoost container in SageMaker is **1.7**; the reference metrics were measured
  on **3.2.0**; local training uses **3.4.1**. Metrics move with the version — always
  report which one produced the numbers.
- **XGBoost 3.x writes UBJSON when the file extension is unrecognised.**
  `save_model("model.xgb")` produces UBJSON, and reloading it prints
  `Unknown file format: 'xgb'. Using UBJSON (ubj) as a guess`. It does load (UBJSON
  is supported from XGBoost 1.6), but the extension is misleading and the load is
  untested against a real container. Lab 5 should save an explicit `model.json` or
  verify the container load before deploying from `northstar-churn-models`.

---

## 8. How Tyler wants work done here

This is the part that is easy to get wrong. These are observed preferences, not
generic advice.

- **Verify before you claim.** Tyler consistently values evidence over assertion.
  When a claim is checkable, check it: run the plan, grep the state file, make the
  API call. Empirical checks that paid off in practice: a local `terraform_data`
  fixture to settle `-target` destroy semantics, and a live tool-calling call to the
  model proxy. **Say plainly when something is unverified, and label unknowns as
  unknowns.**
- **Correct yourself openly.** Getting the AgentCore key ARN wrong twice was handled
  by saying so immediately and re-verifying. Do that rather than quietly moving on.
- **The lab instructions take precedence — but verify their AWS specifics.** Expect
  small errors in the specs and treat exact AWS operations with "a small grain of
  salt", while trusting the overall intent.
- **Ask structured questions when a decision is genuinely open.** Use the
  multi-option question tool with real trade-offs rather than guessing at a
  preference. Don't ask about things you can determine yourself.
- **Explain for someone new to classical ML.** Tyler has real LLM/agent experience
  but is new to traditional model training, so explain AUC, class imbalance, splits
  and confidence intervals plainly. Do not dumb down the agent/platform material.
- **Cost and "will I be surprised by a bill?" matter as much as correctness.** Propose
  the cheaper path, quantify it, and never leave a resource that bills.
- **Prefer open-source and cheap models; avoid Anthropic by choice.** The agent model
  is a self-hosted LiteLLM proxy (`deepseek-flash`), with `openai.gpt-oss-20b-1:0`
  (Apache-2.0) on Bedrock as a one-flag fallback. Keep the backend switchable.
  A fallback ladder should escalate to bigger **open-weight** models, never Anthropic.
- **Write documentation a beginner can follow**, with the reasoning and the rejected
  alternative included — not just the commands.
- **Commits**: descriptive subject, body explaining the *why* and the trade-offs, then
  push. Report the subject and hash back.
- **Multi-session work is normal.** Keep `AGENTS.md`, `docs/lab3-plan.md` and memory up
  to date so a fresh session can start from the repo rather than from a transcript.

---

## 9. Repo conventions

- **Scripts**: `scripts/` holds `bootstrap-state.sh`, `check-secrets.sh`,
  `verify-lab1.sh`, `verify-lab2.sh`, `teardown-lab2.sh`, the Lab 3 evidence and
  teardown scripts, and the pause/resume trio. All are `bash` and idempotent.
- **Evidence lives in the repo.** Graded artifacts go to `docs/` (e.g.
  `docs/lab3-evidence/`); logs captured with `2>&1 | tee`. If it is not committed
  under a tag, it was not done.
- **`deployment/configs/` is the Lab 5 deployment as code**: the canary endpoint
  config (with `DataCaptureConfig`, which is immutable), the rollback alarm
  (`ModelLatency` p95, `200000` µs), scalable target, scaling policy, the rollback
  action script, and the one-row `sample.csv`. Validate those JSON files against
  botocore's `ParamValidator` before spending live endpoint minutes on them.
- **LocalStack covers `vpc`, `storage` and `iam` only** (`make local-validate`), with
  the NAT Gateway and lifecycle rules disabled. SageMaker, Glue and Feature Store are
  not emulated.
- **`verify-lab1.sh` reads all five Terraform outputs**, so those outputs must keep
  existing in `environments/dev/outputs.tf`.
- Don't reorganise `modules/` or rename outputs casually — Labs 4–6 and the Lab 1/2
  verification scripts depend on the current shape.

---

## 10. Keep this file current

**If you learn something durable, add it here before you finish the session.**

What belongs:

- Anything that cost you **more than ~10 minutes** to discover.
- **Cost facts** and billing traps, especially anything that bills while idle.
- **Verified AWS/Terraform/IAM behaviour**, with the evidence that settled it.
- **Corrections** to something this file previously said.
- **Tyler's preferences**, when he states one or when feedback implies one.

What does not: step-by-step lab instructions (those live in `docs/lab3-plan.md`),
per-session status (that is `docs/lab3-handoff.md`), or anything already documented
upstream.

Keep entries **short and specific** — one line plus the reason. Prefer a table or a
bulleted rule over a paragraph. Prune anything that stops being true; a stale
instruction file is worse than none.
