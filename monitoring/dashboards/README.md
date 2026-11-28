# NorthStar-AI-Platform dashboard

`northstar-dashboard.json` is a byte-for-byte export of the live CloudWatch
dashboard `NorthStar-AI-Platform` (`aws cloudwatch get-dashboard`). One widget
per monitoring layer, all five present:

| Widget | Layer | Metric |
| --- | --- | --- |
| 1 | Infrastructure | `/aws/sagemaker/Endpoints` `CPUUtilization` (champion) |
| 2 | Infrastructure | `/aws/sagemaker/Endpoints` `MemoryUtilization` (champion) |
| 3 | Pipeline | `Glue` `glue.driver.aggregate.numCompletedTasks` / `numFailedTasks` |
| 4 | Model | `NorthStar/ChurnModel` `DriftDetected` |
| 5 | Application | `AWS/SageMaker` `ModelLatency` p95 (champion) |
| 6 | Business | `NorthStar/ChurnModel` `ChurnAlertVolume` |

## Notes

- **Pipeline widget.** Glue job metrics live in the **`Glue`** namespace with
  names prefixed `glue.driver.aggregate.` — not `AWS/Glue`, and not bare
  `numFailedTasks`. They are published only when the job runs with
  `--enable-metrics true`, which `infrastructure/modules/glue/main.tf` now sets.
  A job run after that change populates the widget. `AWS/Glue` carries only the
  service-level `ResourceUsage` metric.
- **`numFailedTasks` alone cannot see a driver failure** (trap 14): a job that
  dies before Spark tasks run reports `numFailedTasks = 0`. That is why the
  failure *alert* is the EventBridge `Glue Job State Change` rule documented in
  `../alerts/README.md`; the dashboard widget is a trend view, not the alarm.
- **Re-uploading.** `aws cloudwatch put-dashboard --dashboard-name
  NorthStar-AI-Platform --dashboard-body file://monitoring/dashboards/northstar-dashboard.json`
  is free and needs no running endpoint.
