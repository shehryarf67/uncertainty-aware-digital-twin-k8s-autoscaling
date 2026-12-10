"""Run isolated, paired follow-up trials using the archived K3s harness."""
import argparse
import asyncio
import fcntl
import hashlib
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import shutil
import sys

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))
from matched_expansion import run as previous
import experiments as harness
import controller_v2


# Each variant changes only its listed controller mechanism.
CHANGES = {
    "no_margin": ("upper=point+margin", "margin=0.;upper=point"),
    "one_cycle": ("horizon=max(2,min(6,math.ceil(self.startup/self.period)+1))", "horizon=1"),
    "no_pressure": ("self.safe_work*self.factor", "self.safe_work"),
    "no_hold": ("self.emergency_hold=3", "self.emergency_hold=0"),
    "no_buffer_replicas": ("self.safe_work*self.factor))+2", "self.safe_work*self.factor))"),
    "no_readiness": ("self.down>=3 and ready>=current", "self.down>=3"),
    "no_lead_tracking": ("if self.pending_scale is not None and ready>=self.pending_scale[1]:", "if False:"),
}
HPA_SETTINGS = {"hpa70": (70, 24, 8), "hpa55": (55, 24, 8), "hpa70_slowdown": (70, 60, 8),
                "hpa70_floor4": (70, 24, 4)}
FIXED = {"fixed8": 8, "fixed12": 12}


def freeze():
    prior = previous.read(SOURCE / "matched_expansion/protocol.json")
    seeds = [3011, 3037, 3061, 3083, 3109]
    base = {key: prior[key] for key in ("initial_replicas", "replica_limit", "slo", "timing_validity")}
    scenarios = {}
    plan = []
    for seed in seeds:
        rng = random.Random(seed)
        names = ["abrupt_batch", "sustained_continuous"]
        rng.shuffle(names)
        for name in names:
            cfg = prior["scenarios"][name]
            # The seed changes offered traffic independently as well as request timing.
            scenario = f"{name}-{seed}"
            scenarios[scenario] = {"active_seconds": cfg["active_seconds"],
                                   "rates": [max(1, round(rate * rng.uniform(.85, 1.15)))
                                             for rate in cfg["rates"]],
                                   "units": cfg["units"]}
            policies = ["guarded", *HPA_SETTINGS, *FIXED, *CHANGES]
            rng.shuffle(policies)
            plan.extend({"workload": name, "scenario": scenario, "seed": seed, "policy": policy}
                        for policy in policies)
    files = [Path(__file__), SOURCE / "experiments.py", SOURCE / "controller_v2.py",
             SOURCE / "matched_expansion/protocol.json", SOURCE / "matched_expansion/run.py",
             *[SOURCE / f"development-capacity-{n:02d}/summary.json" for n in range(1, 4)]]
    return {**base, "scenarios": scenarios, "plan": plan, "startup_delay_seconds": 5,
            "hpa_settings": {key: list(value) for key, value in HPA_SETTINGS.items()},
            "fixed_replica_counts": FIXED, "ablations": {key: list(value) for key, value in CHANGES.items()},
            "comparison_scope": "Single-host, short-window follow-up with randomized offered rates",
            "retry_rule": "Retry timing-invalid attempts once; never retry an SLO miss.",
            "source_sha256": {str(path.relative_to(SOURCE)): hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in files}}


def variant(policy):
    if policy not in CHANGES:
        return controller_v2.GuardedController
    old, new = CHANGES[policy]
    source = (SOURCE / "controller_v2.py").read_text()
    if source.count(old) != 1:
        raise ValueError(f"Ablation target changed: {policy}")
    namespace = {}
    exec(compile(source.replace(old, new), f"controller_v2.py:{policy}", "exec"), namespace)
    return namespace["GuardedController"]


async def run(root, plan_only):
    root.mkdir(parents=True, exist_ok=True)
    protocol = freeze()
    path = root / "protocol.json"
    if path.exists():
        if previous.read(path)["protocol"] != protocol:
            raise RuntimeError("Frozen plan differs")
    else:
        previous.save(path, {"frozen_utc": datetime.now(timezone.utc).isoformat(), "protocol": protocol})
    if plan_only:
        return
    kube = previous.kubectl
    kube("wait", "--for=condition=Ready", "node", "--all", "--timeout=180s")
    kube("top", "nodes")
    deployment = json.loads(kube("get", "deploy/twin-service", "-o", "json"))
    original_count = deployment["spec"]["replicas"]
    env = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    if next(e["value"] for e in env if e["name"] == "STARTUP_DELAY") != "5":
        raise RuntimeError("Unexpected startup delay")
    if json.loads(kube("get", "hpa", "-o", "json"))["items"]:
        raise RuntimeError("Research namespace already has an autoscaler")
    api = harness.api
    valid, invalid = [], []
    try:
        for index, cell in enumerate(protocol["plan"], 1):
            policy = cell["policy"]
            scenario, seed = cell["scenario"], cell["seed"]
            mode = "cpu_hpa" if policy in HPA_SETTINGS else "static" if policy in FIXED else "guarded"
            trial_protocol = dict(protocol, replica_limit=FIXED.get(policy, 16))
            harness.ROOT = root / policy
            for n in range(1, 4):
                file = Path(f"development-capacity-{n:02d}/summary.json")
                destination = harness.ROOT / file
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SOURCE / file, destination)
            harness.GuardedController = variant(policy)

            def apply_hpa(method, route, body=None):
                if method == "POST" and route == harness.HPA:
                    target, stabilization, minimum = HPA_SETTINGS[policy]
                    spec = body["spec"]
                    spec["minReplicas"] = minimum
                    spec["metrics"][0]["resource"]["target"]["averageUtilization"] = target
                    spec["behavior"]["scaleDown"]["stabilizationWindowSeconds"] = stabilization
                    created = api(method, route, body)
                    actual = created["spec"]
                    actual_target = actual["metrics"][0]["resource"]["target"]["averageUtilization"]
                    if (actual_target, actual["behavior"]["scaleDown"]["stabilizationWindowSeconds"],
                            actual["minReplicas"], actual["maxReplicas"]) != (target, stabilization, minimum, 16):
                        raise RuntimeError("HPA settings did not persist")
                    return created
                return api(method, route, body)

            harness.api = apply_hpa
            for attempt in (1, 2):
                folder = harness.ROOT / "results/live" / f"{scenario}-{seed}-{mode}-attempt{attempt:02d}"
                summary = folder / "summary.json"
                if summary.exists():
                    result = previous.read(summary)
                else:
                    if folder.exists():
                        folder.rename(folder.with_name(f"{folder.name}-interrupted-{datetime.now(timezone.utc):%s}"))
                    print(f"START {index}/{len(protocol['plan'])} {policy} {scenario} attempt {attempt}", flush=True)
                    result = await harness.trial(trial_protocol, scenario, seed, mode, attempt)
                entry = dict(cell, path=str(folder.relative_to(root)))
                if result["protocol_valid"]:
                    valid.append(entry)
                    break
                invalid.append(entry)
            previous.save(root / "progress.json", {"processed": index, "valid": valid, "invalid": invalid})
    finally:
        kube("delete", "hpa/research-cpu", "--ignore-not-found=true")
        kube("scale", "deploy/twin-service", f"--replicas={original_count}")
    previous.save(root / "complete.json", previous.read(root / "progress.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--freeze-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "run.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(run(args.output.resolve(), args.freeze_only))
