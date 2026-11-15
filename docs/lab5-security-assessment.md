# Lab 5 Security Assessment — NorthStar churn prediction

System under assessment: the churn model's production path — `features/` Parquet in
`northstar-dev-data-345594594463`, the registered model package, the real-time
endpoint `northstar-churn-prod` with its two variants and data capture, and the three
Lab 2 service roles that every one of those steps runs as.

## 3a. STRIDE threat model

| Threat | STRIDE category | Likelihood | Impact | Mitigation | AWS control |
| --- | --- | --- | --- | --- | --- |
| A party other than the campaign service invokes the endpoint and harvests scores for accounts it does not own | Spoofing | L | M | Only SigV4-authenticated principals may call `InvokeEndpoint`; scope the action to the calling application role and pin `aws:PrincipalArn` in an endpoint resource policy | IAM policy on `sagemaker:InvokeEndpoint`; SageMaker endpoint resource-based policy (**not yet configured — gap**) |
| A tampered or unapproved model artifact is served as production | Tampering | L | H | Deployment requires an `Approved` package; approval is a recorded human decision; the artifact is immutable and versioned and its provenance pins commit `2bede516` and the feature snapshot | SageMaker Model Registry (`PendingManualApproval` default), S3 versioning, CodeBuild auto-rejects a package when a build fails after registration |
| A bad feature job silently changes what the model learns, because `DataEngineer` can overwrite `processed/` and `features/` wholesale | Tampering | M | H | The **`northstar-dev-DataEngineer` role contains this blast radius**: it can rewrite the feature prefixes but is denied by omission any write to `artifacts/`, so it cannot alter the deployed model; its only `sagemaker` permissions are Feature Store record writes (`PutRecord`, `DescribeFeatureGroup`, `CreateFeatureGroup`). Feature drift is caught before promotion by the CI parity test, which recomputes the time-sensitive columns from `processed/` and fails the build on mismatch | Prefix-scoped IAM statements; `tests/test_data.py` gate in CodeBuild |
| Membership inference: repeated scoring reveals whether a person was in the training set | Information disclosure | M | H | The payload carries 11 aggregate numeric features and no identifiers; responses are a score only; captured payloads expire after 7 days (plus 1 day to the noncurrent version) so the query history does not accumulate | Data capture lifecycle rule `expire-datacapture`; DynamoDB-free stateless scoring; caller-side rate limiting |
| A compromised training or serving container exfiltrates data | Information disclosure | M | M | **The `northstar-dev-MLEngineer` role contains the read blast radius**: it can read only `features/` and `artifacts/`, and is denied by omission `raw/`, the Glue catalog and Athena, so raw purchase history is unreachable from the serving path. This roles boundary does **not** restrict egress — see the gap below | Least-privilege IAM policy; `S3DataCaptureWrite` scoped to `datacapture/*` |
| **Gap:** a compromised container can send whatever it *can* read to any internet host | Information disclosure | M | M | None today. Neither IAM role restricts network egress, the models were created without `EnableNetworkIsolation`, and the endpoint has no `VpcConfig`. Required: `EnableNetworkIsolation`, or a VPC with no NAT/IGW plus an S3 gateway endpoint | **Missing** — documented gap, remediation is a model-level change, not a policy change |
| An invocation flood drives latency and cost | Denial of service | M | M | Target tracking is capped at `MaxCapacity` 3 so scaling cannot run away; a p95 latency alarm bounds the damage; only authenticated principals can invoke | Application Auto Scaling + `northstar-churn-rollback-model-latency` alarm; **no WAF or API Gateway throttle in front — gap** |
| Every traffic shift must be attributable to a person | Repudiation | L | M | `UpdateEndpointWeightsAndCapacities`, `PutMetricAlarm` and `CreateEndpointConfig` are all CloudTrail events carrying the caller identity; capture records the request and response per invocation | CloudTrail (management events); data capture; **capture does not record caller identity, and `InvokeEndpoint` data events are off by default — gap** |
| A human identity with `AdministratorAccess` is the only identity that can change the endpoint, IAM or the registry | Elevation of privilege | L | H | MFA on the console session, no long-lived access keys anywhere (the `tf` profile delegates to a short-lived login session), `scripts/check-secrets.sh` scans history, `.gitignore` excludes `.env`/`*.tfvars`/`*.tfstate` | IAM + STS login sessions; secret scanning in CI. **Gap:** the service roles' least privilege is undone by the admin human identity — there is no permission boundary, SCP or break-glass separation |

**Where the roles stop and where they do not.** The three roles bound *what a
compromised workload can read and write*: `MLEngineer` cannot touch raw customer data
or the catalog, `DataEngineer` cannot touch the model, `ModelMonitor` is read-only.
They do not bound *where data can go* (no network isolation), *how fast a caller can
ask* (no throttle), or *what the human operator can do* (a single admin identity).
Those three are the real residual risks, and none of them is an IAM policy away.

## 3b. Data classification

| Asset | Tier | Encryption today | Standard this tier requires | Why that choice | IAM access policy | Third-party shareable |
| --- | --- | --- | --- | --- | --- | --- |
| Customer PII (`raw/customers/`: `CUST-########`, purchase attributes; **no names, emails, addresses or card numbers are ingested**) | Restricted | SSE-S3 (AES256) | SSE-KMS (customer-managed key) | The key is only pseudonymous, and the CRM can re-identify it; a CMK gives a key policy, per-role `kms:Decrypt`, key-usage audit and instant revocation, none of which SSE-S3 provides | `DataEngineer` read via the crawler; `MLEngineer` denied by omission | No |
| Transaction history (`processed/customers/`, 157,627 rows) | Confidential | SSE-S3 | SSE-KMS | Every row joins to a person through `customer_id`; same re-identification argument as raw, one hop removed | `DataEngineer` write, `MLEngineer` read | Only as a pseudonymised extract under a DPA |
| Behavioral clickstream | Confidential | not ingested by this platform | SSE-KMS if added | Session-level identifiers plus inferred interests; also consent-dependent under ePrivacy, which purchase records are not | none today | No |
| Product catalog | Public | SSE-S3 | SSE-S3 | No personal data; default S3-managed encryption is sufficient, and a CMK would add key-policy and per-request KMS cost with no confidentiality benefit | any authenticated principal | Yes |
| Model weights (`artifacts/training/`) | Confidential | SSE-S3 | SSE-S3 + registry gate | Not personal data directly, but it enables inversion and extraction; access is already prefix-scoped and read-only for `ModelMonitor`, and the artifact never leaves the account, so a CMK buys little here | `MLEngineer` read/write, `ModelMonitor` read-only | No |
| Inference logs (data capture, `datacapture/`) | Restricted | SSE-S3 | SSE-KMS | It stores the exact feature vector **and** the score for a named account — the most directly linkable asset in the pipeline — under a 7-day + 1-day lifecycle | `MLEngineer` write-only, `ModelMonitor` read | No |
| Feature Store records (online store + `features/` offline table) | Restricted | SSE-S3 for the offline Parquet; the online store uses AWS-owned keys (**no KMS key configured**) | SSE-KMS | One row per customer holding every behavioural aggregate — the single highest-value join in the platform | `DataEngineer` write, `MLEngineer` read, `ModelMonitor` read | No |

**SSE-S3 versus SSE-KMS, stated plainly.** Today **every** prefix in
`northstar-dev-data-345594594463` uses `AES256` (SSE-S3), and the Feature Store online
store has no customer-managed key. SSE-S3 encrypts at rest with AWS-managed keys, so
it protects against disk-level exposure but gives the organisation no key policy,
no ability to revoke a principal's decryption, and no independent audit of key use.
SSE-KMS is required where the asset is personal data or directly joins to it, because
the key becomes the enforcement and audit point that survives a bucket-policy
mistake. Public and non-personal assets (product catalog) and in-account artifacts
(model weights) are deliberately left on SSE-S3: a CMK there converts every read into
a KMS API call and adds a key policy to maintain, without changing who can read the
object. The remediation is one CMK with S3 Bucket Key enabled, `kms:Decrypt` granted
per role, and the lifecycle rules unchanged.

## 4. Privacy impact assessment

### 4.1 Personal data inventory

| Pipeline stage | Personal data present | Notes |
| --- | --- | --- |
| Raw ingestion (`raw/customers/`) | `customer_id` (`CUST-########`), `purchase_date`, `order_value`, `num_items`, `payment_method`, `channel`, `store_id`, `product_category` | Pseudonymous key only. Names, emails, addresses, phone numbers and card data live in NorthStar's CRM and never enter this pipeline |
| Processed (`processed/customers/`) | the same fields, cleaned and normalised, one row per transaction | 157,627 rows over 9,999 customers |
| Feature engineering (`features/`) | 11 aggregate behaviour features, `loyalty_tier`, `churn_risk_score`, `churn_label` | Aggregation reduces detail but does not anonymise: one row per customer is highly identifying |
| Training | a snapshot of that feature table plus the 90-day outcome label | the snapshot is what makes retraining reproducible |
| Scoring (endpoint + data capture) | the 11-feature vector and the returned score, per account | written as JSONL under `datacapture/`, as the endpoint's execution role |
| Logs | invocation metadata in CloudWatch; control-plane changes in CloudTrail | payloads are not written to CloudWatch by default |

Special-category data (health, ethnicity, religion, biometrics) is neither collected
nor derivable from these fields. `payment_method` is a coarse category, not an
instrument number.

### 4.2 Lawful basis

**Legitimate interests — GDPR Art. 6(1)(f).** NorthStar processes existing customers'
purchase history to predict who is about to lapse so retention effort is spent where
it works. The three-part test holds: the interest is real and commercial rather than
speculative; prediction from aggregate purchase behaviour is the least intrusive way
to serve it — no contact data, no browsing history, no special-category fields; and a
customer of a retailer reasonably expects their purchase record to inform how the
retailer manages the relationship, with Art. 21 objection available and honoured by
suppressing scores for that account.

*Contractual necessity* was rejected: churn prediction is not needed to take payment
or deliver an order, so Art. 6(1)(b) does not reach it. *Consent* was rejected as
both impractical and less protective: obtaining and tracking consent from 9,999
customers, with a reliable withdrawal path, is unworkable at this scale, and a
consent-based training set would be self-selected in a way that biases the model
against exactly the customers it is meant to help. Legitimate interests also imposes
the balancing test and the objection right, which is the accountability this use case
actually needs.

### 4.3 Data minimisation

| Considered and excluded | Why |
| --- | --- |
| Name, email, postal address, phone | Not needed to predict churn from behaviour; would raise the impact of any leak from pseudonymous to directly identifying |
| Payment instrument, bank details | No predictive value and the highest possible breach cost |
| Age, gender, and other protected attributes | Not needed, and using them in a retention score invites discriminatory outcomes |
| Raw clickstream events | The behavioural signal is already captured by frequency, basket and channel ratios; event-level logs would multiply the data volume and the re-identification risk |
| Row-level `store_id` and `product_category` | Retained only indirectly, through `category_diversity_score` and `online_to_store_ratio` |
| `churn_risk_score` | A recency heuristic that duplicates `days_since_last_purchase`; excluded from the training feature list so the model cannot simply relearn the baseline |

The model consumes **11** of the 16 columns available; the rest are keys, labels and
derived fields. Customer-level aggregation is in itself a minimisation step: the
platform never stores the full transaction-level history in the feature layer.

### 4.4 Right to erasure workflow — `customer_id = CUST-00123456`

**(a) Raw S3.** The bucket is versioned, so `aws s3 rm` only writes a delete marker
and the historical bytes remain readable by version ID. Locate the object(s)
containing the customer (Athena over the crawler table), rewrite the affected
partitions without those rows, then delete the prior **object versions** as well as
the delete markers, for the `raw/customers/` prefix.

**(b) Feature Store — the two stores behave differently.** The **online store** is a
key-value store: `DeleteRecord(FeatureGroupName, RecordIdentifierValueAsString=
"CUST-00123456", EventTime=...)` removes it immediately. The **offline store** is
append-only Parquet behind a Glue table: a delete is not an operation it supports.
Today the pipeline writes an `is_deleted` tombstone and every read filters on
`is_deleted = false`, which hides the record from consumers — but the row is still
physically present. Real erasure means rewriting the offline-store Parquet without
that customer, deleting the noncurrent versions of the affected objects, and
refreshing the Glue table. Documenting that the tombstone is *not* erasure is the
point: a tombstone plus a versioned bucket is a claim of deletion with no deletion
behind it.

**(c) Model training data.** There is a snapshot (the feature table URI recorded in
the package's `training_data_s3_uri`) and there is the trained artifact. Purge the
snapshot objects and their versions; the artifact is addressed in (e).

**(d) Inference logs.** Capture objects are JSONL under
`datacapture/northstar-churn-prod/<variant>/<yyyy>/<mm>/<dd>/<hh>/`. Identify the
objects holding that customer's requests, delete the objects **and** their noncurrent
versions. Anything older than 8 days is already gone through the 7-day + 1-day
lifecycle. Endpoint CloudWatch logs carry invocation metadata, not payloads.

**(e) The model, and which step is hardest.** **The trained model is the hardest
step, and it is not a delete operation at all.** The weights are a distributed
numeric summary of every training row: no index maps a score to a customer, so there
is no row to delete, and removing one record does not remove its influence from the
booster's structure. The only sound remedy is to retrain from the cleansed feature
table, re-run the approval gate against the fresh metrics, deploy the replacement
through the canary, and then delete the superseded packages and their artifacts —
while recording that earlier versions may retain influence. The offline Feature
Store is the runner-up, because append-only history means erasure is a partition
rewrite plus version deletion rather than an API call.

*At submission the endpoint is deleted — `docs/lab5-teardown-output.txt` records zero
endpoints, endpoint configs and scalable targets — so no new capture is written.
Retention of what was captured during the monitoring window is enforced by the bucket
lifecycle rules described above, not by the endpoint's life.*
