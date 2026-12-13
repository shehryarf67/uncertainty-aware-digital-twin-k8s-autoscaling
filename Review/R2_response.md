# R2 response to Dr. Farhan Aadil

*Matching Replica Reserves in Kubernetes Autoscaling: A Single-Host Comparison of CPU HPA and Guarded Control*

Thank you for the four comments. The responses below refer to the revised manuscript and its archived live Kubernetes results.

## 1. Make the matched-reserve comparison the central result

**Comment.** Lead with the result at equal replica floors and use the unequal-floor comparison as motivation. Consider a title that emphasizes the importance of reserves.

**Response.** The revised title names the matched comparison and its single-host scope. In the nine exploratory pairs, HPA and guarded control both passed every trial, and HPA used 39.1% fewer desired pod-minutes. In the larger frozen cohort, the saving was 32.9% (95% seed-block interval 32.3–33.6%), with 19/28 HPA passes and 18/28 guarded passes. We report both findings in their respective cohorts. The original unequal-floor and exploratory cohorts used different seeds, and the primary 56 trials hold the floor fixed. We therefore use the data to support matching reserves before comparing controllers. Establishing that reserve is the primary causal determinant would require a design that independently varies it across both policies. The pass-rate interval also leaves room for differences between the policies.

**Manuscript changes.** Title, Abstract, Introduction, Expanded Matched-Floor and Threshold Results, Exploratory Matched-Floor Results, Discussion and Conclusion.

## 2. Expand the matched-floor experiment and report paired uncertainty

**Comment.** Raise the matched-floor trial count from 18 to at least 50, add seeds and workload diversity, and report confidence intervals and paired tests.

**Response.** We completed 56 valid live trials in 28 pairs, crossing seven seeds with previous batch, abrupt batch, continuous traffic and a sustained 60-RPS step at higher CPU work. Both controllers started with eight ready replicas, shared an 8–16 replica range and used a configured five-second startup delay. The trials covered 125,034 requests. HPA-minus-guarded results were +3.57 percentage points for pass rate (95% CI −17.86 to +17.86, sign-flip p = 1.000), +0.305 points for mean violations (95% CI −0.641 to +1.263, p = 0.609), and −9.33 desired pod-minutes (95% CI −9.60 to −9.10, p = 0.016). Holm-adjusted p was 0.047 for allocation and 1.000 for each SLO endpoint. The seven seed blocks are the resampling units.

**Manuscript changes.** Expanded Matched-Floor and Capacity-Threshold Experiments, Expanded Matched-Floor and Threshold Results, Table 2 and Reproducibility.

## 3. Clarify the role of the Prophet–LSTM reproduction

**Comment.** Test the historical forecaster in the live control loop or move the reproduction to an appendix and explain its role.

**Response.** We moved the historical reproduction to Appendix A and state that the live rule uses its own request history. We retained the historical trace checks to document what was reproduced. The longer live trials replay rescaled trace counts as offered traffic. They are separate from testing Prophet–LSTM as a controller input. The main results also distinguish live demand-bound coverage (150/195 forecasts, 76.9%) from request SLO attainment.

**Manuscript changes.** Related Work, Live Demand-Bound Coverage, Baseline, Component and Trace Follow-up, and Appendix A.

## 4. Vary the capacity threshold by ±20%

**Comment.** Report how changing the calibrated capacity threshold affects SLO compliance and allocation.

**Response.** We ran 16 new trials at 0.8C and 1.2C and matched them to nominal-C trials across four seeds and two workloads. Every setting passed 4/4 abrupt trials and 0/4 sustained trials. Compared with nominal C, mean violations changed by −3.03 percentage points at 0.8C (95% CI −13.69 to +4.40) and −6.02 at 1.2C (95% CI −18.41 to +0.75). Allocation changed by +0.28 desired pod-minutes (95% CI +0.10 to +0.46) and −0.21 (95% CI −0.32 to −0.13), respectively. The wide intervals and four seed blocks limit what we can conclude about generalization.

**Manuscript changes.** Expanded Matched-Floor and Capacity-Threshold Experiments, Table 2, Expanded Matched-Floor and Threshold Results, and Conclusion.

[Revised manuscript on Overleaf](https://www.overleaf.com/project/6b1677514e11bd4b791aae61) · [Frozen protocols and evidence](https://github.com/shehryarf67/uncertainty-aware-digital-twin-k8s-autoscaling/tree/review/matched-reserve-20261207/Review)
