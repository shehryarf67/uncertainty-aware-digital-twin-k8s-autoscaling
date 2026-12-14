# Response to Dr. Sheraz’s second-round review

*Matching Replica Reserves in Kubernetes Autoscaling: A Single-Host Comparison of CPU HPA and Guarded Control*  
14 December 2026 • Review copy

Thank you for identifying the importance of the eight-replica floor. We went back to the sampled replica counts and request logs. Three schedules explain 88.4% of the aggregate difference in requested pod-minutes. HPA stayed at its floor on all three. We have narrowed the interpretation accordingly.

## R1. Did the workloads exercise HPA?

*Report desired and ready peaks, specify the sustained step, check feasibility at sixteen and qualify the allocation claim.*

**Response.** Both HPA peaks were eight in 21 trials. On the sustained step both reached fifteen at seeds 2027 and 2053 and sixteen in the five remaining runs. Both guarded peaks were sixteen in all 28 runs. Dividing the sum of guarded minus HPA pod-minutes for the 21 floor-bound pairs by that sum for all 28 gives 88.4%. Within the seven sustained pairs the mean difference was 4.33 pod-minutes, calculated before rounding. The narrow interval on the overall 32.9% reduction is conditional on this schedule mix.

The sustained schedule consists of sixteen eight-second blocks at 6, 6, 9, 15, 60, 60, 60, 60, 60, 60, 38, 38, 18, 12, 8 and 5 requests/s. The work multiplier is 1.4 from 32 to 96 seconds and one elsewhere. Each run sends 4,120 requests.

We ran a separate fixed-sixteen feasibility check using the same seven schedules. Six valid trials passed. The mean violation rate was 1.20% and the mean allocation was 34.16 desired pod-minutes. Seed 2027 had 335 of the 346 violations in 28,840 requests. We kept that failure. The first attempt at seed 2039 exceeded the 500 ms dispatch cutoff (1,253 ms). The valid retry had two violations. The seven valid runs establish that the schedule can pass on this host. Starting with sixteen ready pods in a later campaign precludes a direct causal comparison with the eight-pod starts.

We took the reviewer's option of narrowing the claim. We have no new intermediate-load trial that establishes an advantage when both controllers must scale.

**Changes.** Abstract, Introduction, Sections 5.1 and 6.1, Figure 2, Discussion and Conclusion. The file [round2-trials.csv](round2-trials.csv) records each attempt's peaks, seed and disposition.

## R2. Reconcile the zero-violation results

*Compare the repeated workloads and explain the change in outcomes.*

**Response.** The previous batch, abrupt batch and continuous schedules occur in three cohorts. The sustained step is outside this comparison.

| Cohort | Guarded passes | HPA passes | Largest valid dispatch delay |
|---|---:|---:|---:|
| Unequal floors | 15/15 | 1/15 | 178 ms |
| Exploratory equal floors | 9/9 | 9/9 | 220 ms |
| Matched, shared schedules | 17/21 | 19/21 | 93 ms |
| Equal floors pooled | 26/30 | 28/30 | |
| All three pooled | 41/45 | 29/45 | |

The largest valid delay was lower in the later matched cohort despite the new failures. Dispatch lag alone is an inadequate explanation. We cannot separate host contention, timing of reconciliation and seed effects across campaigns. The last row combines two HPA minimum settings and is descriptive only.

**Changes.** Sections 6.4 and 6.6 identify which results were specific to the earlier runs. The Discussion separates the allocation and compliance findings.

## R3. Invalid attempts and missing trials

*Report exclusions by workload and policy and assess sensitivity to missing observations.*

**Response.** There were no exclusions or retries in any of the eight matched workload-policy cells (56 runs). The separate threshold study retried the 0.8C sustained condition at seed 2063 once successfully. All 70 abrupt follow-up conditions were valid on the first attempt. The table covers all 70 sustained follow-up conditions.

| Policy | Invalid attempts | Retries | Missing conditions |
|---|---:|---:|---:|
| Fixed eight | 0 | 0 | 0 |
| Fixed twelve | 2 | 1 | 1 |
| HPA 55% | 0 | 0 | 0 |
| HPA 70% | 0 | 0 | 0 |
| HPA 70%, floor four | 3 | 2 | 1 |
| HPA 70%, 60 s scale-down | 1 | 1 | 0 |
| Guarded | 1 | 1 | 0 |
| No two-pod buffer | 2 | 1 | 1 |
| No hold | 2 | 1 | 1 |
| No lead tracking | 2 | 1 | 1 |
| No demand margin | 2 | 1 | 1 |
| No pressure factor | 3 | 2 | 1 |
| No readiness check | 2 | 1 | 1 |
| One cycle | 1 | 1 | 0 |
| **Total** | **21** | **13** | **8** |

Five retries recovered valid observations. We retained all attempts and used complete pairs for contrasts. Scoring missing conditions first as failures and then as passes gives 2–3/5 for fixed twelve and 0–1/5 for floor-four HPA. The two main policies remain at 1/5 each. The corresponding component bounds appear below. This analysis allows missingness to differ by policy.

**Changes.** Sections 6.1 and 6.9, Figure 4 and the trial ledger.

## R4. Threshold sensitivity and component effects

*Show each component and limit the interpretation of calibration.*

**Response.** At 0.8C, C and 1.2C, all four abrupt trials passed and all four sustained trials failed. Allocation moved slightly. These observations do not establish that threshold calibration improves attainment. We removed the performance characterization from the abstract and describe the actual comparison in Table 1.

| Live variant | Abrupt | Sustained | Sustained passes out of five under extreme imputations |
|---|---:|---:|---:|
| Guarded | 4/5 | 1/5 | 1 |
| No two-pod buffer | 3/5 | 0/4 | 0–1 |
| No hold | 4/5 | 0/4 | 0–1 |
| No lead tracking | 4/5 | 1/4 | 1–2 |
| No demand margin | 3/5 | 0/4 | 0–1 |
| No pressure factor | 5/5 | 2/4 | 2–3 |
| No readiness check | 3/5 | 2/4 | 2–3 |
| One cycle | 5/5 | 0/5 | 0 |

With four or five valid trials per cell we cannot confidently rank the components.

**Changes.** Abstract, Table 1, Sections 6.1 and 6.9, Figure 4 and Discussion.

## R5. Cohort names and statistical methods

*Distinguish the two bootstrap analyses and correct the controller name.*

**Response.** The matched cohort is the 56-run comparison. Its intervals use 20,000 draws from seven seed blocks. The unequal-floor cohort uses the 3,125 ordered resamples of five seeds. We label the nine exploratory pairs separately and use “Guarded control” in Table 3.

**Changes.** Sections 5.1, 5.2, 5.4, 6.4, 6.6 and 7 and Table 3.

## R6. Contributions and follow-up outcomes

*State the contributions and include recovery, fixed twelve, trace results and actual resource measurements.*

**Response.** The Introduction now identifies the matched comparison, repeatability audit and live component and trace evidence. Fixed twelve passed 2/4 sustained trials against 1/5 each for guarded control and 70% HPA. Guarded control recovered in a median 28 versus 56 seconds at normal startup and 40 versus 56 seconds at slower startup. Both missed the full-trial objective in those sustained startup tests. All 18 trace runs passed. HPA at 70% requested 38.2% fewer pod-minutes on NASA-HTTP and 23.6% fewer on WorldCup98.

| Trace policy | Samples | Median node CPU, cores | Median total pod working set, MiB | Throttled CFS periods |
|---|---:|---:|---:|---:|
| Guarded | 224 | 1.205 | 142.9 | 13,337/348,984 (3.82%) |
| HPA 55% | 227 | 1.079 | 117.3 | 10,031/310,895 (3.23%) |
| HPA 70% | 227 | 1.074 | 117.2 | 9,328/311,532 (2.99%) |

We excluded fifteen measurements before a break of more than 90 seconds in one recording. Node CPU includes processes outside the service. CFS percentages use summed increments for service containers visible in adjacent samples.

**Changes.** Abstract, Introduction, Sections 6.7 and 6.9, Discussion and Conclusion.

## Visual comparisons requested by Dr. Farhan Aadil

Figure 2 plots allocation by workload against eight pods held for 128 seconds. Figure 4 shows passes, failures and missing runs separately for the seven component checks and guarded control. The manuscript has four figures and six tables.

## Administrative items

The review draft restores the six names and affiliations from the earlier manuscript. We credited A.M. for the investigation and F.A. for reviewing the results presentation and recommending visual comparisons. Before submission, the authors need to confirm the byline, order, affiliations, contributions including M.K.A.’s role, and final text in writing. If a co-author is a guest editor of the selected issue, the team must disclose that role and arrange independent handling or select another venue. This draft makes no claim of unanimous approval.

## Reproducing the checks

From the repository root with Python 3.12 or later, run `python Review/audit_round2.py` and `python Review/trace_resources.py`. The first reads archived attempts, checks request outcomes and timing, and regenerates the CSV. The second reads the long-run telemetry. The new [fixed-sixteen archive](fixed16-evidence.tar.gz) is separate from the frozen matched campaign. To repeat this reference on the configured K3s testbed, use `python matched_expansion/fixed16.py /path/to/new-run` from `research-reproduction/revision-20261114` with the same service and proxy as the matched runs. Use an empty output directory for a fresh campaign.

