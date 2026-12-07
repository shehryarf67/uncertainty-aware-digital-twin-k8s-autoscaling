"""Run the separately frozen live matched-floor and capacity experiments."""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))
import experiments as harness

KUBECTL = (
    "/opt/guruge-reproduction/bin/k3s", "kubectl", "--kubeconfig",
    "/opt/guruge-reproduction/kubeconfig.yaml", "-n", "twin-research",
)


def kubectl(*args):
    return subprocess.check_output([*KUBECTL, *args], text=True, timeout=230)


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def freeze():
    prior = read(SOURCE / "reserve-followup/frozen-protocol.json")
    scenarios = {name: prior["scenarios"][name] for name in
                 ("legacy_batch", "abrupt_batch", "continuous")}
    scenarios["sustained_continuous"] = {
        "active_seconds": 8,
        "rates": [6, 6, 9, 15, 60, 60, 60, 60, 60, 60, 38, 38, 18, 12, 8, 5],
        "units": [1] * 4 + [1.4] * 8 + [1] * 4,
    }
    seeds = [2027, 2039, 2053, 2063, 2081, 2089, 2099]
    sensitivity_names = {"abrupt_batch", "sustained_continuous"}
    plan = []
    for seed in seeds:
        rng = random.Random(seed)
        names = list(scenarios)
        rng.shuffle(names)
        for name in names:
            treatments = [("guarded", 1.0), ("cpu_hpa", 1.0)]
            if seed in seeds[:4] and name in sensitivity_names:
                treatments.extend([("guarded", .8), ("guarded", 1.2)])
            rng.shuffle(treatments)
            plan.extend(dict(scenario=name, seed=seed, mode=mode, multiplier=multiplier)
                        for mode, multiplier in treatments)
    documents = ["experiments.py", "controller_v2.py", "../contribution/controller.py",
                 "reserve-followup/frozen-protocol.json", "matched_expansion/run.py",
                 "matched_expansion/analyze.py"]
    documents.extend(f"development-capacity-{i:02d}/summary.json" for i in range(1, 4))
    return {
        "scenarios": scenarios, "seeds": seeds, "plan": plan,
        "replica_limit": 16, "initial_replicas": 8, "startup_delay_seconds": 5,
        "slo": prior["slo"], "timing_validity": prior["timing_validity"],
        "retry_rule": "Retry protocol-invalid attempts once; keep both attempts and report incomplete blocks.",
        "matched_analysis": "Paired within seed and workload. Aggregate with seed-block inference; four workload types fixed.",
        "sensitivity_analysis": "Multiply the fitted, capped C by 0.8 or 1.2 after fitting. Compare with nominal C within seed and workload.",
        "source_sha256": {name: hashlib.sha256((SOURCE / name).read_bytes()).hexdigest()
                          for name in documents},
    }


async def run(root, plan_only):
    root.mkdir(parents=True, exist_ok=True)
    frozen_path = root / "protocol.json"
    protocol = freeze()
    if frozen_path.exists():
        existing = read(frozen_path)
        existing.pop("frozen_utc")
        if existing != protocol:
            raise RuntimeError("Frozen protocol or input files changed")
    else:
        save(frozen_path, {**protocol, "frozen_utc": datetime.now(timezone.utc).isoformat()})
    if plan_only:
        return

    api = harness.api
    controller = harness.GuardedController

    def matched_api(method, path, body=None):
        if method == "POST" and path == harness.HPA:
            body["spec"]["minReplicas"] = 8
            created = api(method, path, body)
            if (created["spec"]["minReplicas"], created["spec"]["maxReplicas"]) != (8, 16):
                raise RuntimeError("Unexpected HPA bounds")
            return created
        return api(method, path, body)

    def install_guard(multiplier):
        def make_guard(*args, **kwargs):
            guard = controller(*args, **kwargs)
            guard.safe_work *= multiplier
            return guard
        harness.GuardedController = make_guard

    harness.api = matched_api
    kubectl("wait", "--for=condition=Ready", "node", "--all", "--timeout=180s")
    kubectl("top", "nodes")
    deployment = read_deployment = json.loads(kubectl("get", "deploy/twin-service", "-o", "json"))
    pod = deployment["spec"]["template"]["spec"]["containers"][0]
    delay = next(entry["value"] for entry in pod["env"] if entry["name"] == "STARTUP_DELAY")
    if delay != "5":
        raise RuntimeError(f"Expected 5-second service startup, found {delay}")
    if json.loads(kubectl("get", "hpa", "-o", "json"))["items"]:
        raise RuntimeError("An HPA already exists in the research namespace")
    save(root / "environment.json", {"startup_delay": delay, "image": pod["image"],
         "node_versions": [node["status"]["nodeInfo"] for node in
                           json.loads(kubectl("get", "nodes", "-o", "json"))["items"]]})
    original_replicas = read_deployment["spec"]["replicas"]
    valid = []
    exhausted = []
    try:
        for index, cell in enumerate(protocol["plan"], 1):
            name, seed, mode, multiplier = (cell[k] for k in ("scenario", "seed", "mode", "multiplier"))
            harness.ROOT = root / f"capacity-{round(multiplier * 100)}"
            install_guard(multiplier)
            for i in range(1, 4):
                file = Path(f"development-capacity-{i:02d}/summary.json")
                target = harness.ROOT / file
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SOURCE / file, target)
            for attempt in (1, 2):
                folder = harness.ROOT / "results/live" / f"{name}-{seed}-{mode}-attempt{attempt:02d}"
                summary = folder / "summary.json"
                if summary.exists():
                    result = read(summary)
                else:
                    if folder.exists():
                        folder.rename(folder.with_name(folder.name + f"-interrupted-{datetime.now(timezone.utc):%Y%m%d%H%M%S}"))
                    print(f"START {index}/{len(protocol['plan'])} {cell} attempt {attempt}", flush=True)
                    result = await harness.trial(protocol, name, seed, mode, attempt)
                if result["protocol_valid"]:
                    valid.append({**cell, "path": str(folder.relative_to(root))})
                    break
            else:
                exhausted.append(cell)
            save(root / "progress.json", {"processed": index, "valid": valid, "exhausted": exhausted})
    finally:
        kubectl("delete", "hpa/research-cpu", "--ignore-not-found=true")
        kubectl("scale", "deploy/twin-service", f"--replicas={original_replicas}")
    save(root / "complete.json", {"processed": len(protocol["plan"]), "valid": valid, "exhausted": exhausted})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--freeze-only", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.output.resolve(), args.freeze_only))
