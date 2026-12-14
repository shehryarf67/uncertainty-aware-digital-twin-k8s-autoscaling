"""Separate feasibility check on the seven sustained-step schedules."""
import asyncio
import json
import sys
from pathlib import Path

import shutil
from run import SOURCE, freeze, harness, kubectl, read, save


async def main(root):
    protocol = freeze()
    protocol["plan"] = [dict(scenario="sustained_continuous", seed=seed, mode="static")
                        for seed in protocol["seeds"]]
    protocol["initial_replicas"] = 16
    for key in ("matched_analysis", "sensitivity_analysis"):
        protocol.pop(key)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "protocol.json"
    if path.exists() and read(path) != protocol:
        raise ValueError("Protocol changed")
    save(path, protocol)
    kubectl("top", "nodes")
    deployment = json.loads(kubectl("get", "deploy/twin-service", "-o", "json"))
    env = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    if next(e["value"] for e in env if e["name"] == "STARTUP_DELAY") != "5":
        raise RuntimeError("Unexpected startup delay")
    if json.loads(kubectl("get", "hpa", "-o", "json"))["items"]:
        raise RuntimeError("Active autoscaler")
    for index in range(1, 4):
        relative = Path(f"development-capacity-{index:02d}/summary.json")
        (root / relative).parent.mkdir(exist_ok=True)
        shutil.copyfile(SOURCE / relative, root / relative)
    harness.ROOT = root
    valid = []
    try:
        for seed in protocol["seeds"]:
            for attempt in (1, 2):
                directory = root / "results/live" / f"sustained_continuous-{seed}-static-attempt{attempt:02d}"
                summary = directory / "summary.json"
                if summary.exists():
                    result = read(summary)
                else:
                    if directory.exists():
                        directory.rename(directory.with_name(directory.name + "-interrupted"))
                    result = await harness.trial(protocol, "sustained_continuous", seed, "static", attempt)
                if result["protocol_valid"]:
                    valid.append(result)
                    break
            save(root / "valid.json", valid)
    finally:
        kubectl("scale", "deploy/twin-service", f"--replicas={deployment['spec']['replicas']}")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]).resolve()))
