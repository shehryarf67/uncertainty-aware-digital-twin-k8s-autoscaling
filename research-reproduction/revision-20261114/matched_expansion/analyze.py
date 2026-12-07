"""Recompute request outcomes and estimate paired effects by resampling seed blocks."""
import argparse
from collections import defaultdict
import csv
from itertools import product
import json
from pathlib import Path

import numpy as np


def load_trial(folder, scenario):
    saved = json.loads((folder / "summary.json").read_text())
    with (folder / "requests.csv").open(newline="") as handle:
        requests = list(csv.DictReader(handle))
    samples = json.loads((folder / "replicas.json").read_text())
    observations = json.loads((folder / "observations.json").read_text())
    count = sum(int(rate * scenario["active_seconds"]) for rate in scenario["rates"])
    bad = sum(int(row["status"]) != 200 or float(row["latency_ms"]) > 500
              for row in requests)
    valid = (saved["status"] == "completed" and len(requests) == count
             and len({row["request_id"] for row in requests}) == count
             and len(observations) == len(scenario["rates"])
             and samples and all("desired" in sample for sample in samples)
             and max(float(row["schedule_delay_ms"]) for row in requests) < 500
             and max(b["time"] - a["time"] for a, b in zip(samples, samples[1:])) < 3
             and max(row["decision_time_seconds"] - row["cutoff_seconds"] for row in observations) < 1)
    if not valid or saved["slo_bad_count"] != bad or saved["requests"] != count:
        raise ValueError(f"Trial does not match archived evidence: {folder}")
    allocation = sum(a["desired"] * (b["time"] - a["time"]) / 60
                     for a, b in zip(samples, samples[1:]))
    pod_minutes = saved["desired_pod_minutes"]
    if pod_minutes + 1e-9 < allocation:
        raise ValueError(f"Allocation is below the observed sample intervals: {folder}")
    return [100 * bad / count, float(100 * bad <= count), pod_minutes, count]


def compare(pairs):
    # The complete-block requirement keeps workload composition fixed in each draw.
    by_seed = defaultdict(list)
    for seed, first, second in pairs:
        by_seed[seed].append((first, second))
    if not pairs:
        return {"pairs": 0, "complete_seeds": 0}
    first, second = np.asarray([(a, b) for _, a, b in pairs]).transpose(1, 0, 2)
    result = {"pairs": len(pairs), "seeds": len(by_seed),
              "first_mean_violation_pct": float(first[:, 0].mean()),
              "second_mean_violation_pct": float(second[:, 0].mean()),
              "first_slo_passes": int(first[:, 1].sum()), "second_slo_passes": int(second[:, 1].sum()),
              "first_pod_minutes": float(first[:, 2].mean()), "second_pod_minutes": float(second[:, 2].mean()),
              "requests": int(first[:, 3].sum() + second[:, 3].sum())}
    result["first_allocation_saving_pct"] = 100 * (1 - first[:, 2].mean() / second[:, 2].mean())
    sizes = {len(block) for block in by_seed.values()}
    if len(by_seed) < 2 or len(sizes) != 1:
        return result
    blocks = np.asarray([block for block in by_seed.values()]).mean(axis=1)
    differences = blocks[:, 0, :3] - blocks[:, 1, :3]
    n = len(blocks)
    rng = np.random.default_rng(7623)
    draw = rng.integers(0, n, size=(20000, n))
    bootstrap = blocks[draw].mean(axis=1)
    distribution = bootstrap[:, 0, :3] - bootstrap[:, 1, :3]
    ratio = 100 * (1 - bootstrap[:, 0, 2] / bootstrap[:, 1, 2])
    signs = np.asarray(list(product((-1, 1), repeat=n)))
    null = signs @ differences / n
    for index, label in enumerate(("violation_pp", "slo_pass_fraction", "pod_minutes")):
        effect = differences[:, index].mean()
        result[label] = {"first_minus_second": float(effect),
                         "ci_95": np.quantile(distribution[:, index], [.025, .975]).tolist(),
                         "paired_sign_flip_p": float((abs(null[:, index]) >= abs(effect) - 1e-12).mean())}
    result["first_allocation_saving_ci_95"] = np.quantile(ratio, [.025, .975]).tolist()
    return result


def analyze(root):
    protocol = json.loads((root / "protocol.json").read_text())
    state = json.loads((root / "complete.json").read_text())
    data = {}
    for cell in state["valid"]:
        name, seed, policy, multiplier = (cell[k] for k in ("scenario", "seed", "mode", "multiplier"))
        data[name, seed, policy, multiplier] = load_trial(root / cell["path"], protocol["scenarios"][name])

    def report(names, seeds, first, second):
        by_workload = {}
        all_pairs = []
        complete = {seed for seed in seeds if all(
            (name, seed, *method) in data for name in names for method in (first, second))}
        for name in names:
            pairs = [(seed, data[name, seed, *first], data[name, seed, *second])
                     for seed in seeds if (name, seed, *first) in data and (name, seed, *second) in data]
            by_workload[name] = compare(pairs)
            all_pairs.extend(pair for pair in pairs if pair[0] in complete)
        return {"by_workload": by_workload, "all_workloads_complete_seeds": compare(all_pairs),
                "total_available_pairs": sum(row["pairs"] for row in by_workload.values())}

    names, seeds = list(protocol["scenarios"]), protocol["seeds"]
    return {"attempt_cells": state["processed"], "valid_trials": len(data), "exhausted": state["exhausted"],
            "matched": report(names, seeds, ("cpu_hpa", 1.0), ("guarded", 1.0)),
            "sensitivity": {str(multiplier): report(
                ["abrupt_batch", "sustained_continuous"], seeds[:4],
                ("guarded", multiplier), ("guarded", 1.0)) for multiplier in (.8, 1.2)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.output), indent=2))
