"""Summarise sampled resources from uninterrupted segments of completed trace trials."""
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
from statistics import median
import tarfile

archive = Path(__file__).parent / "sheraz-followup/long-evidence.tar.gz"


def counters(row):
    result = defaultdict(dict)
    for line in row["throttling"]:
        if 'container="service"' in line:
            name, labels = line.split("{", 1)
            labels, value = labels.split("}", 1)
            result[labels][name] = float(value.split()[0])
    return result


def deltas(first, second):
    a, b = counters(first), counters(second)
    for key in a.keys() & b.keys():
        metrics = ("container_cpu_cfs_periods_total", "container_cpu_cfs_throttled_periods_total")
        if all(k in a[key] and k in b[key] for k in metrics):
            periods, throttled = (b[key][k] - a[key][k] for k in metrics)
            if 0 <= throttled <= periods and periods > 0:
                yield periods, throttled


with tarfile.open(archive) as tar:
    samples = defaultdict(list)
    periods = defaultdict(list)
    for member in tar:
        if not member.name.endswith(".jsonl"):
            continue
        policy = member.name.split("/")[0]
        records = [json.loads(line) for line in tar.extractfile(member)]
        # A restarted trial can append to a prior interrupted telemetry file.
        start = 0
        for i, (a, b) in enumerate(zip(records, records[1:])):
            gap = datetime.fromisoformat(b["timestamp"]) - datetime.fromisoformat(a["timestamp"])
            if gap.total_seconds() > 90:
                start = i + 1
        rows = records[start:]
        print(member.name, len(rows), "earlier samples excluded", start)
        for row in rows:
            if row.get("node_cpu") and row["pods"] and all(
                "workingSetBytes" in (p["memory"] or {}) for p in row["pods"]
            ):
                samples[policy].append((row["node_cpu"]["usageNanoCores"]/1e9,
                                        sum(p["memory"]["workingSetBytes"] for p in row["pods"])/2**20))
        for a, b in zip(rows, rows[1:]):
            periods[policy].extend(deltas(a, b))
    for policy, rows in samples.items():
        cpu, memory = zip(*rows)
        total, throttled = map(sum, zip(*periods[policy]))
        print(policy, len(rows), median(cpu), median(memory), total, throttled, 100*throttled/total)

