# Expanded matched-reserve experiment

This campaign reuses the frozen live harness from its parent directory. The archived 18 trials and the startup-delay campaign remain separate. The new campaign fixes the configured startup delay at five seconds. The schedule and source hashes are recorded in `protocol.json`.

From `revision-20261114`, with Python 3.12 and the project's existing NumPy, scikit-learn and HTTPX environment:

```sh
python matched_expansion/run.py /path/to/native-linux-output --freeze-only
python matched_expansion/run.py /path/to/native-linux-output
python matched_expansion/analyze.py /path/to/native-linux-output > expanded-analysis.json
```

Running trials requires the existing local K3s research deployment, metrics service, five-second pod startup and loopback Kubernetes proxy. See the parent reproduction instructions for cluster setup. Use native Linux storage for request logs. A rerun in the same directory verifies the frozen protocol and reuses trials already archived there.

The analysis checks request counts, unique IDs, outcome classification and timing validity directly against the logs. Desired pod-minutes include the final partial sample interval as recorded in the harness summary. The available samples permit a lower-bound check because the frozen harness omits the exact end timestamp. For pooled estimates, the analysis resamples complete seed blocks and enumerates seed-level sign flips. A wide interval or a non-significant test leaves open practically important differences.

When the complete analysis is available, prepare a candidate TeX file for editorial and PDF review:

```sh
python matched_expansion/prepare_results.py expanded-analysis.json paper/main.tex revised-main.tex
```

This populates the manuscript's results section. The abstract, introduction, discussion and conclusion require review against the final results before publication.
