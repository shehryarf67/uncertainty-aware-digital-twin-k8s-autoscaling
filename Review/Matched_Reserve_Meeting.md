# Matched-reserve revision for the co-author meeting

The [original Overleaf manuscript](https://www.overleaf.com/project/6aa02e6f2330abb830c9a283) and the [separate review copy](https://www.overleaf.com/project/6b1677514e11bd4b791aae61) can be opened side by side. GitHub records the manuscript changes on its own review branch. The review copy carries the author list already present in the live original at the time of duplication.

| Co-author request | Change in the review copy | What to discuss |
| --- | --- | --- |
| 1. Make the matched reserve the focus | The title poses the reserve-versus-controller question. The abstract and introduction lead with the matched-floor results. The original unequal-floor comparison motivates the design. | In the exploratory cohort both controllers met the SLO in nine of nine pairs. HPA used 17.09 versus 28.07 desired pod-minutes, a 39.1% reduction. The unequal-floor and matched cohorts used different seeds. The guarded no-floor ablation also passed all 15 original cells. These comparisons do not isolate a universal causal effect of the reserve. |
| 2. Expand to at least 50 live matched-floor trials | The frozen plan schedules 56 trials in 28 pairs, with seven new seeds and four workloads, including a sustained high-load step. Both policies use the same eight-ready start, 8–16 bounds and 5-second configured startup. | Review per-workload pass counts and violations before discussing pooled effects. Compare paired 95% intervals and two-sided seed-block tests. A failure to detect a difference does not prove equivalence. The original 18-trial follow-up and previous startup-delay trials remain separate. |
| 3. Separate Prophet–LSTM | The historical trace reproduction and its coverage analysis move to an appendix. The live controller continues to use recent request counts. | Confirm that retaining the trace reproduction in the appendix is useful for reproducibility. The minute-scale trace results do not establish a benefit for an eight-second live control loop. |
| 4. Vary the capacity threshold by ±20% | The sensitivity protocol adds 16 live trials at 0.8C and 1.2C on abrupt and sustained loads, matched against nominal-C trials at the same four seeds. The multiplier is applied to the fitted, capped threshold. | Compare SLO pass rates, mean violation percentages and desired pod-minutes. Review abrupt and sustained load separately before making a calibration or deployment claim. |

## Discussion order

1. Start with the exploratory matched-floor finding and the difference between an eight-ready start and an enforced eight-replica floor.
2. Review the expanded paired estimates, including their uncertainty and any workload-dependent differences.
3. Review threshold sensitivity and the already observed startup-delay trade-off. Both controllers met the SLO on abrupt load. Under sustained overload neither met the trial SLO, although the guarded policy recovered sooner.
4. Settle the headline once the new results are available. An affirmative claim that the reserve matters more would require evidence that separates replica floor effects from controller effects.

The expanded campaign is complete. All 72 trials passed protocol validation.

## Completed results

| Comparison | Observed result | Paired 95% seed-block interval and sign-flip test |
| --- | --- | --- |
| Matched floor, SLO pass rate | HPA 19/28, guarded control 18/28 | HPA minus guarded +3.57 pp, CI [−17.86, 17.86], p = 1.000 |
| Matched floor, mean trial violations | HPA 3.29%, guarded control 2.98% | +0.305 pp, CI [−0.641, 1.263], p = 0.609 |
| Matched floor, desired allocation | HPA 19.03, guarded control 28.36 pod-minutes | −9.33 pod-minutes, CI [−9.60, −9.10], p = 0.016. Relative reduction 32.9%, CI [32.3%, 33.6%]. |
| 0.8C vs. C | Same SLO pass counts across eight pairs | Violations −3.03 pp, CI [−13.69, 4.40], p = 0.875. Allocation +0.28 pod-minutes, CI [0.10, 0.46], p = 0.125. |
| 1.2C vs. C | Same SLO pass counts across eight pairs | Violations −6.02 pp, CI [−18.41, 0.75], p = 0.625. Allocation −0.21 pod-minutes, CI [−0.32, −0.13], p = 0.125. |

On the sustained workload, HPA passed zero of seven trials and guarded control passed one. In the four-seed sensitivity subset all three thresholds passed every abrupt trial and missed every sustained trial. Discuss the allocation saving as the clearest finding. The wide SLO intervals leave room for meaningful differences.

## Declarations

The review copy adds the supplied funding and conflict statements, describes the testbed and aggregate traces in the ethics statement, and links the publicly available evidence. B.H. is credited for supervision, project administration, manuscript review and improvements. Confirm the exact CRediT roles for A.M. and F.A. before submission.
