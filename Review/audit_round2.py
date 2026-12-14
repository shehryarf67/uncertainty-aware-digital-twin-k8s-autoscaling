"""Build a trial-level audit from archived raw samples. Run with Python 3.12+."""
import csv
import json
import tarfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory

review = Path(__file__).resolve().parent
source = review.parent / "research-reproduction/revision-20261114"
rows = []


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def collect(root, cohort):
    for path in sorted(root.glob(("*/" if cohort == "short" else "") + "results/live/*/summary.json")):
        s = read(path)
        if cohort in ("unequal", "exploratory") and s["controller"] not in ("guarded", "cpu_hpa"):
            continue
        policy = s["controller"]
        if cohort == "short":
            policy = path.relative_to(root).parts[0]
        name = s["scenario"].split("-")[0]
        samples = read(path.parent / "replicas.json")
        with (path.parent / "requests.csv").open(newline="") as requests:
            req = list(csv.DictReader(requests))
        obs = read(path.parent / "observations.json")
        bad = sum(int(r["status"]) != 200 or float(r["latency_ms"]) > 500 for r in req)
        lag = max(float(r["schedule_delay_ms"]) for r in req)
        valid = (s["status"] == "completed" and len(req) == s["expected_requests"]
                 and len(set(r["request_id"] for r in req)) == len(req)
                 and len(obs) == 16 and lag < 500
                 and all("desired" in x and "ready" in x for x in samples)
                 and max(b["time"] - a["time"] for a, b in zip(samples, samples[1:])) < 3
                 and max(o["decision_time_seconds"] - o["cutoff_seconds"] for o in obs) < 1)
        if (valid, len(req), bad) != (s["protocol_valid"], s["requests"], s["slo_bad_count"]):
            raise ValueError(f"Raw observations disagree with {path}")
        if cohort == "fixed16":
            if len(req) != 4120 or any(x.get("desired",16) != 16 for x in samples):
                raise ValueError(f"Unexpected fixed policy at {path}")
        rows.append(dict(cohort=cohort, workload=name, policy=policy, seed=s["seed"],
                         attempt=s["attempt"], valid=s["protocol_valid"],
                         max_desired=max(a["desired"] for a in samples if "desired" in a),
                         max_ready=max(a["ready"] for a in samples if "ready" in a),
                         dispatch_ms=s["max_schedule_delay_ms"], requests=s["requests"],
                         violations=s["slo_bad_count"], passed=100*s["slo_bad_count"] <= s["requests"],
                         allocation=s["desired_pod_minutes"]))


for label, directory in [("unequal",source), ("exploratory",source/"reserve-followup")]:
    collect(directory, label)
with TemporaryDirectory() as temp:
    for archive, label in [("expanded-live-evidence.tar.gz","matched"),
                           ("sheraz-followup/short-evidence.tar.gz","short"),
                           ("fixed16-evidence.tar.gz","fixed16")]:
        root = Path(temp)/label
        with tarfile.open(review/archive) as tar:
            tar.extractall(root,filter="data")
        if label == "fixed16":
            p = read(root/"protocol.json")
            if (p["seeds"] != matched["seeds"] or
                p["scenarios"]["sustained_continuous"] != matched["scenarios"]["sustained_continuous"]):
                raise ValueError("Feasibility and matched protocols differ")
        if label == "matched":
            matched = read(root/"protocol.json")
            collect(root/"capacity-100", label)
            for level in ("80","120"):
                collect(root/("capacity-"+level),"threshold-"+level)
        else:
            collect(root, label)
with (review/"round2-trials.csv").open("w",newline="",encoding="utf-8") as out:
    writer = csv.DictWriter(out, fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
groups = defaultdict(list)
for r in rows:
    groups[r["cohort"],r["workload"],r["policy"]].append(r)
for key, group in sorted(groups.items()):
    valid = [r for r in group if r["valid"]]
    print(*key, "invalid",len(group)-len(valid),"retries",sum(r["attempt"]>1 for r in group),
          "pass",sum(r["passed"] for r in valid),len(valid),
          "peaks",dict(Counter((r["max_desired"],r["max_ready"]) for r in valid)),
          "dispatch",round(median(r["dispatch_ms"] for r in valid),1) if valid else None)



fixed = [r for r in rows if r["cohort"] == "fixed16"]
good = [r for r in fixed if r["valid"]]
assert sorted(set(r["seed"] for r in fixed)) == sorted(matched["seeds"])
for seed in matched["seeds"]:
    attempts = sorted([r for r in fixed if r["seed"] == seed], key=lambda x:x["attempt"])
    assert [r["attempt"] for r in attempts] == ([1] if attempts[0]["valid"] else [1,2])
if good:
    print("Fixed sixteen",sum(r["passed"] for r in good),"of",len(good),
          "mean violation %",mean(100*r["violations"]/r["requests"] for r in good),
          "mean desired pod-minutes",mean(r["allocation"] for r in good))
for cohort in ("matched","short"):
    by_policy = [r for r in rows if r["cohort"] == cohort]
    print(cohort, "valid",sum(r["valid"] for r in by_policy),"attempts",len(by_policy))

live = [r for r in rows if r["cohort"] == "matched" and r["valid"]]
assert len(live) == 56
floor = [r for r in live if r["workload"] != "sustained_continuous"]
assert len(floor) == 42
def gap(group):
    return sum((1 if r["policy"] == "guarded" else -1)*r["allocation"] for r in group)
print("Share of aggregate allocation difference from floor-bound schedules (%)",100*gap(floor)/gap(live))
print("Sustained mean difference", (gap(live)-gap(floor))/7)
for cohort in ("unequal", "exploratory", "matched"):
    shared = [r for r in rows if r["cohort"] == cohort and r["valid"] and r["workload"] != "sustained_continuous"]
    print(cohort, "worst valid dispatch (ms)",max(r["dispatch_ms"] for r in shared))
    for policy in ("guarded","cpu_hpa"):
        group = [r for r in shared if r["policy"] == policy]
        print(policy, "passed", sum(r["passed"] for r in group), "of",len(group))

