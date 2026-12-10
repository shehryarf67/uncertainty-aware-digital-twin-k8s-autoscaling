"""Run 20-minute live trace-driven trials on the existing single-host testbed."""
import argparse
import asyncio
import csv
from datetime import datetime
import fcntl
import hashlib
import inspect
import json
from pathlib import Path
import random
from statistics import median

import run as followup

harness = followup.harness
original_freeze = followup.freeze


def trace_windows(path):
    with path.open(newline="") as handle:
        values = list(csv.DictReader(handle))
    # Three disjoint 20-minute windows from the held-out final 30 percent.
    # Require consecutive minute rows and a nonzero rate profile.
    first = len(values) * 7 // 10
    offsets = [first, first + (len(values) - first) // 3, first + 2 * (len(values) - first) // 3]
    for offset in offsets:
        for start in range(offset, min(offset + 500, len(values) - 19)):
            window = values[start:start + 20]
            times = [datetime.fromisoformat(row["minute"]) for row in window]
            if all((b - a).total_seconds() == 60 for a, b in zip(times, times[1:])):
                counts = [int(row["count"]) for row in window]
                if median(counts) > 0:
                    yield window[0]["minute"], counts
                    break
        else:
            raise ValueError(f"No contiguous trace window: {path} at {offset}")


def freeze():
    protocol = original_freeze()
    datasets = followup.SOURCE.parent / "datasets"
    protocol["comparison_scope"] = "1200-second trace-driven measurement on the existing single K3s node"
    protocol["trace_rate_mapping"] = "counts / within-window median times 22 requests/s, clamped to 6--60; minute rates sampled on 8-second decision boundaries"
    protocol["scenarios"] = {}
    protocol["plan"] = []
    protocol["trace_windows"] = {}
    protocol["startup_delay_seconds"] = 5
    for dataset_index, name in enumerate(("nasa", "fifa")):
        path = datasets / f"{name}.csv"
        protocol["source_sha256"][f"../datasets/{name}.csv"] = hashlib.sha256(path.read_bytes()).hexdigest()
        for index, (timestamp, counts) in enumerate(trace_windows(path)):
            seed = 4101 + 100 * dataset_index + index
            scenario = f"{name}-{index + 1}"
            rates = [max(6, min(60, round(22 * count / median(counts)))) for count in counts]
            protocol["scenarios"][scenario] = {
                "active_seconds": 8, "rates": [rates[i * 8 // 60] for i in range(150)],
                "units": [1] * 150,
            }
            protocol["trace_windows"][scenario] = {"first_minute": timestamp, "counts": counts}
            policies = ["guarded", "hpa70", "hpa55"]
            random.Random(seed).shuffle(policies)
            protocol["plan"].extend({"workload": name, "scenario": scenario, "seed": seed, "policy": policy}
                                    for policy in policies)
    protocol["source_sha256"]["sheraz_followup/run_long.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return protocol


# Keep the full end-of-trial request CSV. Omit repeated full-file rewrites in
# the timed loop, which otherwise grow quadratically and can delay dispatch.
source = inspect.getsource(harness.trial)
checkpoint = "                save_csv(out/'requests.csv',rows)\n"
if source.count(checkpoint) != 1:
    raise RuntimeError("Unexpected checkpoint in archived trial")
namespace = dict(vars(harness))
exec(compile(source.replace(checkpoint, ""), "long_trial", "exec"), namespace)
trial_code = namespace["trial"].__code__
import types
trial_impl = types.FunctionType(trial_code, vars(harness), "long_trial", (1,))


async def observed_trial(protocol, scenario, seed, mode, attempt=1):
    folder = harness.ROOT / "telemetry"
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{scenario}-{mode}-attempt{attempt:02d}.jsonl"
    stop = asyncio.Event()

    async def monitor():
        node = await asyncio.to_thread(followup.previous.kubectl, "get", "node", "-o", "json")
        name = json.loads(node)["items"][0]["metadata"]["name"]
        prefix = f"/api/v1/nodes/{name}/proxy"
        with out.open("a", encoding="utf-8") as handle:
            while not stop.is_set():
                record = {"timestamp": datetime.now().isoformat()}
                try:
                    response = await asyncio.to_thread(followup.previous.kubectl, "get", "--raw", prefix + "/stats/summary")
                    summary = json.loads(response)
                    record["node_cpu"] = summary["node"].get("cpu")
                    record["pods"] = [{"name": p["podRef"]["name"], "cpu": p.get("cpu"),
                                       "memory": p.get("memory")} for p in summary["pods"]
                                      if p["podRef"]["namespace"] == "twin-research"]
                    cadvisor = await asyncio.to_thread(followup.previous.kubectl, "get", "--raw",
                                                        prefix + "/metrics/cadvisor")
                    record["throttling"] = [line for line in cadvisor.splitlines()
                                            if line.startswith("container_cpu_cfs_")
                                            and 'namespace="twin-research"' in line]
                except Exception as error:
                    record["error"] = type(error).__name__
                handle.write(json.dumps(record) + "\n")
                handle.flush()
                try:
                    await asyncio.wait_for(stop.wait(), 30)
                except TimeoutError:
                    pass

    telemetry = asyncio.create_task(monitor())
    try:
        return await trial_impl(protocol, scenario, seed, mode, attempt)
    finally:
        stop.set()
        await telemetry


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--freeze-only", action="store_true")
    args = parser.parse_args()
    followup.freeze = freeze
    harness.trial = observed_trial
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "run.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(followup.run(args.output.resolve(), args.freeze_only))
