# R3 response to Dr. Sheraz

*Matching Replica Reserves in Kubernetes Autoscaling: A Single-Host Comparison of CPU HPA and Guarded Control*

Thank you for the detailed review. The revision makes the equal-reserve experiment primary and adds two verified live campaigns on the same K3s host. Section names below refer to the revised manuscript.

## T1. Separate the reserve from controller choice

**Comment.** Make the equal-floor comparison primary and add fixed-replica and HPA configuration checks.

**Response.** The main comparison now uses 28 matched pairs with an eight-replica floor. HPA passed 19/28 trials and guarded control passed 18/28. HPA used 32.9% fewer desired pod-minutes (95% CI 32.3–33.6%). The SLO comparison remains uncertain. In the later short sustained-load campaign, fixed eight passed 0/5, fixed twelve passed 2/4, and the two adaptive policies at floor eight each passed 1/5. Floor-four HPA passed 0/4. This gives a check on the reserve without treating the original unequal-floor result as a controller effect.

**Manuscript changes.** Abstract, Introduction, Experimental Design, Expanded Matched-Floor and Threshold Results (Table 2), and Baseline, Component and Trace Follow-up.

## T2. Strengthen the live baselines

**Comment.** Add configurations and a published adaptive comparator. Present the pilot policy as a diagnostic.

**Response.** The short cohort adds fixed eight and fixed twelve, 55% CPU HPA, a 60-second HPA downscale stabilization setting, and a four-replica HPA floor. The 70% target, 24-second downscale window and eight-replica floor serve as the HPA reference. The pilot margin failure is a diagnostic: in 12 of 48 decisions, its latency margin alone exceeded the 500-ms SLO threshold. A published adaptive comparator and a KEDA tuning sweep remain open. Earlier integration runs used a different service and metrics path. A fair comparison needs the same endpoint, trace dispatch, readiness criteria and accounting.

**Manuscript changes.** Initial Controller Diagnosis, Related Work, and Baseline, Component and Trace Follow-up.

## T3. Extend trial duration and test deployment realism

**Comment.** Use longer trace replays and measure contention. Add a realistic application and multi-node test.

**Response.** We replayed three disjoint 20-minute windows per trace from NASA-HTTP and WorldCup98. Three policies saw each rescaled window, for 18 valid trials. They shared an eight-ready start, 8–16 replica bounds and a configured five-second startup delay. All 18 met the SLO. HPA at 70% used 38.2% fewer desired pod-minutes on NASA-HTTP (descriptive paired 95% interval 32.1–41.4%) and 23.6% fewer on WorldCup98 (4.3–42.5%) than guarded control. Each estimate uses three pairs and the exact sign-flip p-value is 0.25 for each allocation difference. These are selected windows on one host and one synthetic CPU-bound service. Multi-node and realistic-service validation remain open.

**Manuscript changes.** Baseline, Component and Trace Follow-up, Discussion and Limitations, and Reproducibility.

## T4. Evaluate parameter dependence and overfitting

**Comment.** Freeze an evaluation on held-out inputs and test headroom, cap, the two-pod increment and the floor.

**Response.** We distinguish the exploratory cohort designed after early outcomes from the later frozen work. The 16 threshold perturbation trials test 0.8C and 1.2C. The short follow-up uses fresh seeded rate schedules and includes a floor-four HPA condition and a guarded variant without the two-pod increment. The long cohort follows a frozen rule for selecting trace windows from the last 30% of each record. Independently varying headroom and cap, and validating on a new service, remain open.

**Manuscript changes.** Experimental Design, Table 2, Baseline, Component and Trace Follow-up, and Discussion and Limitations.

## T5. Clarify replication, exclusions and uncertainty

**Comment.** Use independent replications, document retries, account for multiplicity and report appropriate attainment bounds.

**Response.** The main experiment resamples seven paired seed blocks across the four fixed workloads. We report descriptive paired intervals, sign-flip tests and post-hoc Holm adjustment for three pooled endpoints. The separate short follow-up changes the offered rate schedule as well as timing by seed and stores exact conditional attainment intervals by workload and policy. A timing-invalid attempt allows one retry across policies. An SLO miss stays in the analysis. Of 140 scheduled short conditions, 132 had valid outcomes. Twenty-one timing-invalid attempts left eight conditions without a valid outcome, all in the sustained family. Paired contrasts use complete pairs. The 18 long conditions all validated. The archive records the exclusions. The samples are too small and the workload families too narrow to estimate production rare-event rates.

**Manuscript changes.** Experimental Design, Expanded Matched-Floor and Threshold Results, Baseline, Component and Trace Follow-up, and Reproducibility.

## T6. Report forecast miscoverage and isolate controller components

**Comment.** Explain the coverage shortfall and test whether individual controller rules improve live SLO compliance.

**Response.** We report 150/195 live forecasts covered (76.9%). With up to forty scores, the margin takes the maximum recent error. The recorded misses show that this correction did not attain the intended coverage in those trials. The data cannot isolate the cause of each miss. The isotonic curve's 94.04-ms effective-P99 MAE is conditional on CPU cost measured in the same block. We added separate live ablations of the margin, horizon, pressure factor, hold, two-pod increment, readiness gate and delay tracking. For abrupt traffic, removing the margin increased mean violations by 4.33 percentage points across five pairs (descriptive 95% interval 0.11–12.07 points, exact sign-flip p = 0.25). With four or five pairs per contrast and multiple comparisons, we have insufficient evidence to justify removing individual rules on this basis.

**Manuscript changes.** Controller Revision, Live Demand-Bound Coverage, Development Capacity Checks, and Baseline, Component and Trace Follow-up.

## T7. Clarify what allocation measures

**Comment.** Add ready-replica time, measured CPU and throttling, and characterize the cost trade-off at several reserves.

**Response.** In the 56 matched trials, sampled ready allocation averaged 18.58 pod-minutes for HPA and 26.90 for guarded control. The long archive includes sampled node and pod CPU, pod memory and available CFS counters. Those samples let readers inspect contention. A validated per-policy CPU-seconds estimate, full-run infrastructure cost and a systematic reserve–SLO Pareto frontier remain open. We keep allocation claims in desired or sampled ready pod-minutes.

**Manuscript changes.** Secondary Allocation Diagnostics, Baseline, Component and Trace Follow-up, Discussion and Limitations, and Reproducibility.

## T8. Separate historical forecasting from live evidence

**Comment.** Reduce the Prophet–LSTM material and address its limited training replication.

**Response.** Appendix A documents the historical two-fit reproduction, early stopping, alignment corrections and comparison with persistence. Live scaling uses recent observed rates. Trace replay uses historical counts as load input, with no use of the historical predictor in the control loop. Further training seeds would address variability in that appendix and are outside the live-controller claims.

**Manuscript changes.** Related Work, Baseline, Component and Trace Follow-up, and Appendix A.

## S1. State the contribution against related work

**Comment.** Establish a defensible contribution and explain how it relates to SATA and K-AGRUED.

**Response.** The contribution is a live matched-reserve evaluation and a diagnosis of the pilot's margin-driven feasibility failure. Related Work distinguishes target adjustment in SATA and cooldown-aware forecasting in K-AGRUED from our comparison. Superiority to either would require a shared live benchmark.

**Manuscript changes.** Introduction, Related Work (Table 1), Initial Controller Diagnosis and Conclusion.

## S2. Align the title and terminology with the implemented system

**Comment.** Remove or substantiate the digital-twin and predictive framing.

**Response.** The title now describes a single-host CPU HPA versus guarded-control comparison. The methods explain which demand and readiness measurements drive the actual decision, and where the isotonic response curve is logged as a diagnostic. The added live readiness-gate and delay-tracking ablations are reported as small-sample checks.

**Manuscript changes.** Title, Abstract, Controller Revision (Fig. 1), Baseline, Component and Trace Follow-up, and Conclusion.

## S3. Organize the paper around one comparison

**Comment.** Keep one research question and move secondary studies out of its evidence chain.

**Response.** The main question is how the two controllers trade off violations and allocation at equal replica bounds. The frozen 56-trial comparison leads the methods and results. The unequal-floor runs explain why the matched design was needed. The forecasting reproduction and simulation are in Appendices A and B.

**Manuscript changes.** Introduction, Experimental Design, Results, and Appendices A and B.

## S4. Bound the special-issue scope

**Comment.** Add realistic multi-node or edge-like evaluation, or narrow the claims.

**Response.** The title and limitations specify one local single-node K3s host and one synthetic CPU-bound endpoint. The trace replay extends the observation period on that testbed. Multi-node, edge/IoT and application-transfer validation remain future work.

**Manuscript changes.** Title and Discussion and Limitations.

[Revised manuscript on Overleaf](https://www.overleaf.com/project/6b1677514e11bd4b791aae61) · [Follow-up evidence and analysis](https://github.com/shehryarf67/uncertainty-aware-digital-twin-k8s-autoscaling/tree/review/matched-reserve-20261207/Review/sheraz-followup)
