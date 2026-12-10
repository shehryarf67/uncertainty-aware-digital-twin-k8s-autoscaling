"""Replay completed follow-up trials and summarize paired workload effects."""
import argparse
import json
from pathlib import Path
from statistics import mean
import sys

from scipy.stats import binomtest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from matched_expansion.analyze import compare, load_trial


def analyze(root):
    protocol = json.loads((root / "protocol.json").read_text())["protocol"]
    record = json.loads((root / "complete.json").read_text())
    plan = protocol["plan"]
    if record["processed"] != len(plan):
        raise ValueError("Campaign is incomplete")
    expected = {(cell["workload"], cell["seed"], cell["policy"]) for cell in plan}
    trials = {}
    ready = {}
    telemetry = []
    for cell in record["valid"]:
        key = (cell["workload"], cell["seed"], cell["policy"])
        if key not in expected or key in trials:
            raise ValueError(f"Unexpected or duplicate result: {key}")
        directory = root / cell["path"]
        scenario = protocol["scenarios"][cell["scenario"]]
        trials[key] = load_trial(directory, scenario)
        samples = json.loads((directory / "replicas.json").read_text())
        duration = 8 * len(scenario["rates"])
        ready[key] = sum(a["ready"] * max(0, min(b["time"], duration) - max(a["time"], 0))
                         for a, b in zip(samples, samples[1:])) / 60
    for path in sorted(root.glob("*/telemetry/*.jsonl")):
        records = [json.loads(line) for line in path.read_text().splitlines()]
        telemetry.append({"path": str(path.relative_to(root)), "samples": len(records),
                          "valid_cpu_samples": sum(bool(row.get("node_cpu")) for row in records),
                          "valid_throttling_samples": sum(bool(row.get("throttling")) for row in records)})
    output = {}
    per_policy = {}
    for workload in sorted({key[0] for key in expected}):
        output[workload] = {}
        per_policy[workload] = {}
        for policy in sorted({key[2] for key in expected}):
            keys = [key for key in trials if key[0] == workload and key[2] == policy]
            if not keys:
                continue
            hits = int(sum(trials[key][1] for key in keys))
            summary = {"trials": len(keys), "passes": hits,
                       "mean_violations_pct": mean(trials[key][0] for key in keys),
                       "mean_desired_pod_minutes": mean(trials[key][2] for key in keys),
                       "mean_sampled_ready_pod_minutes": mean(ready[key] for key in keys),
                       "requests": sum(trials[key][3] for key in keys)}
            if "trace_windows" not in protocol:
                ci = binomtest(hits, len(keys)).proportion_ci(confidence_level=.95, method="exact")
                summary["conditional_exact_slo_ci_95"] = [ci.low, ci.high]
            per_policy[workload][policy] = summary
        for policy in sorted({key[2] for key in expected if key[2] != "guarded"}):
            pairs = [(seed, outcome, trials[workload, seed, "guarded"])
                     for (name, seed, tested), outcome in trials.items()
                     if name == workload and tested == policy and (workload, seed, "guarded") in trials]
            output[workload][policy] = compare(pairs)
    return {"scheduled": len(plan), "valid_trials": len(trials),
            "invalid_attempts": len(record["invalid"]),
            "missing_conditions": sorted(expected - trials.keys()),
            "paired_vs_guarded": output, "per_policy": per_policy, "telemetry": telemetry}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", type=Path)
    print(json.dumps(analyze(parser.parse_args().evidence), indent=2))
