"""Audit ready replica allocation for the expanded matched-floor cohort."""
import argparse
import json
from pathlib import Path
from statistics import mean

parser = argparse.ArgumentParser()
parser.add_argument("evidence", type=Path)
args = parser.parse_args()
root = args.evidence
complete = json.loads((root / "complete.json").read_text())
protocol = json.loads((root / "protocol.json").read_text())
trials = {}
for cell in complete["valid"]:
    if cell["multiplier"] != 1:
        continue
    folder = root / cell["path"]
    samples = json.loads((folder / "replicas.json").read_text())
    end = 8 * len(protocol["scenarios"][cell["scenario"]]["rates"])
    assert len(samples) > 1 and all(0 <= s["ready"] <= 16 for s in samples)
    integral = sum(a["ready"] * max(0, min(b["time"], end) - max(a["time"], 0))
                   for a, b in zip(samples, samples[1:])) / 60
    uncovered = max(0, samples[0]["time"]) + max(0, end - samples[-1]["time"])
    trials[cell["scenario"], cell["seed"], cell["mode"]] = (integral, integral + 16 * uncovered / 60)

assert len(trials) == 56
groups = {}
for name in [*protocol["scenarios"], "all"]:
    groups[name] = {}
    for mode in ("cpu_hpa", "guarded"):
        selected = [v for (workload, _, policy), v in trials.items()
                    if policy == mode and name in (workload, "all")]
        groups[name][mode] = {"trials": len(selected),
                              "mean_ready_pod_minutes": mean(x[0] for x in selected),
                              "mean_with_max_edge_padding": mean(x[1] for x in selected)}
print(json.dumps(groups, indent=2))
