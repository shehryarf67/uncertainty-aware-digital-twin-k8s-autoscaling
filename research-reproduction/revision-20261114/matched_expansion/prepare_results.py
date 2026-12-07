"""Build the revised results section from the completed live analysis."""
import argparse
import json
from pathlib import Path


PENDING = (
    "The expanded matched-floor and threshold campaigns are in progress. "
    "The results reported in this draft come from the previously completed cohorts."
)
LABELS = {"legacy_batch": "Previous batch", "abrupt_batch": "Abrupt batch",
          "continuous": "Continuous", "sustained_continuous": "Sustained step"}


def interval(result, key):
    if key not in result:
        return "paired inference unavailable"
    effect = result[key]
    low, high = effect["ci_95"]
    return f"{effect['first_minus_second']:.3f} [{low:.3f}, {high:.3f}] (p={effect['paired_sign_flip_p']:.3f})"


def row(label, result):
    n = result["pairs"]
    if not n:
        return label + r" & 0 & -- & -- & -- \\"
    return (label + f" & {n} & {result['first_slo_passes']}/{n} vs. {result['second_slo_passes']}/{n}"
            f" & {result['first_mean_violation_pct']:.2f} vs. {result['second_mean_violation_pct']:.2f}"
            f" & {result['first_pod_minutes']:.2f} vs. {result['second_pod_minutes']:.2f}" + r" \\")


def render(report):
    matched = report["matched"]
    aggregate = matched["all_workloads_complete_seeds"]
    sensitivity = report["sensitivity"]
    matched_rows = [row(label, matched["by_workload"][name]) for name, label in LABELS.items()]
    threshold_rows = [row(f"${scale}C$ on {LABELS[w].lower()}", sensitivity[scale]["by_workload"][w])
                      for scale in ("0.8", "1.2") for w in ("abrupt_batch", "sustained_continuous")]
    head = r"""\begin{table*}[t]\centering\small
\caption{Live comparisons with equal replica bounds and five-second startup. Pairs compare CPU HPA with guarded control or a perturbed threshold with nominal $C$. Violations and allocation are means in percent and desired pod-minutes.}
\label{tab:expanded}
\begin{tabular}{lrrrr}\toprule
Comparison and workload & Pairs & SLO passes & Violations (\%) & Allocation\\\midrule
\multicolumn{5}{l}{\textit{CPU HPA versus guarded control}}\\
"""
    separator = r"\midrule\multicolumn{5}{l}{\textit{Perturbed versus nominal capacity threshold}}\\"
    tail = r"""\bottomrule\end{tabular}
\end{table*}"""
    table = "\n".join([head, *matched_rows, separator, *threshold_rows, tail])
    text = (
        f"The campaign retained {report['valid_trials']} valid trials across both experiments. "
        f"{len(report['exhausted'])} conditions exhausted their retry. "
        rf"Table~\ref{{tab:expanded}} reports {matched['total_available_pairs']} valid matched-floor pairs. "
    )
    if aggregate["pairs"]:
        text += (
            f"The pooled complete-seed estimate uses {aggregate['pairs']} pairs and "
            f"{aggregate['requests']:,} requests. The HPA-minus-guarded difference in mean "
            f"violation percentage was {interval(aggregate, 'violation_pp')} percentage points. "
            f"The difference in the fraction of SLO-passing trials was {interval(aggregate, 'slo_pass_fraction')}. "
            f"The difference in mean desired pod-minutes was {interval(aggregate, 'pod_minutes')}."
        )
    else:
        text += "The available pairs did not form a complete seed block across all four workloads."
    threshold = []
    for scale, contrast in sensitivity.items():
        result = contrast["all_workloads_complete_seeds"]
        if result["pairs"]:
            threshold.append(f"At ${scale}C$, the mean paired violation change was "
                             f"{interval(result, 'violation_pp')} percentage points and the change in "
                             f"mean desired pod-minutes was {interval(result, 'pod_minutes')}.")
    return "\n\n".join([text, table, " ".join(threshold)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("draft", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = args.draft.read_text(encoding="utf-8")
    if source.count(PENDING) != 1:
        raise ValueError("The draft does not contain exactly one pending-results paragraph")
    results = json.loads(args.results.read_text(encoding="utf-8"))
    if results["attempt_cells"] != 72:
        raise ValueError("The frozen campaign has not been processed")
    # The existing prose retains the simulation interpretation within six tables.
    first = source.index(r"\label{tab:simulation}")
    start = source.rindex(r"\begin{table*}", 0, first)
    end = source.index(r"\end{table*}", first) + len(r"\end{table*}")
    source = source[:start] + source[end:]
    source = source.replace(r"In Table~\ref{tab:simulation}, removing", "In simulation, removing")
    args.output.write_text(source.replace(PENDING, render(results)), encoding="utf-8")
