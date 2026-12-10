# Dr. Sheraz follow-up experiments

The two campaigns run sequentially on the same single-node K3s testbed. Each writes an immutable protocol before starting, stores every valid and invalid attempt on the native Linux filesystem, and leaves the December 7 cohort and its analysis intact.

| Campaign | Design | Outcomes |
| --- | --- | --- |
| Baselines and ablations | Five fresh independently generated rate schedules per workload family. Paired policies see the same schedule and request-time seed. Two families and 14 policies give 140 trials. | SLO attainment, request violations, desired allocation and sampled ready allocation. Conditional exact attainment intervals and paired seed-level comparisons are reported per workload. These intervals do not describe arbitrary workloads or production deployments. |
| Longer trace-driven trials | Three disjoint 20-minute windows per trace, drawn by a fixed rule from the last 30% of NASA and WorldCup. Three policies give 18 live trials. All policies see locally rescaled versions of the same published counts. | The same SLO and allocation outcomes, plus sampled node CPU, workload CPU and memory, and available kubelet CFS throttling counters. Archive telemetry coverage alongside results. |

The short campaign compares the complete guarded controller with fixed 8 and fixed 12, the original HPA 70% target at floor 8, HPA at 55%, a longer HPA scale-down window, and a lower HPA floor. Seven separate variants test the forecast margin, horizon, pressure multiplier, emergency hold, two-replica increment, scale-down readiness gate, and delay tracking. The one-cycle variant changes the forecast horizon itself. The readiness-gate and delay-tracking variants isolate separate roles of readiness observations.

The long campaign uses the same synthetic CPU-bound application. It does not establish multi-node or application-transfer performance. The published Prophet–KEDA stack uses a different application, metrics path, and replica conversion. A common-testbed published baseline still requires adaptation and validation. No comparison is inferred from its earlier integration runs.

To reproduce, use the existing environment documented in the parent revision. Start the loopback proxy and local K3s services, then run:

```sh
python sheraz_followup/run.py /path/to/native-linux/short
python sheraz_followup/run_long.py /path/to/native-linux/long
python sheraz_followup/analyze.py /path/to/native-linux/short
python sheraz_followup/analyze.py /path/to/native-linux/long
```

Run one campaign at a time on the research deployment. Preserve the original result directories and choose fresh paths for new evidence. If a run is interrupted, retain the logs and resume with the same frozen protocol. The local watcher starts the long campaign after the short evidence passes replay and writes its final status with the archive hashes.
