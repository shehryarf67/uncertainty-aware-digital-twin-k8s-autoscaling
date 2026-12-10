"""Wait for the live worker, audit its evidence, then run the long cohort."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tarfile

from analyze import analyze


def save(path, report):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def collect(campaign, output, label):
    report = analyze(campaign)
    save(output / f"{label}-analysis.json", report)
    archive = output / f"{label}-evidence.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for child in sorted(campaign.iterdir()):
            if child.is_dir() or child.name in {"protocol.json", "complete.json"}:
                tar.add(child, arcname=child.name)
    with archive.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    return {"scheduled": report["scheduled"], "valid": report["valid_trials"],
            "archive_sha256": digest}


parser = argparse.ArgumentParser()
parser.add_argument("worker_pid", type=int)
parser.add_argument("short", type=Path)
parser.add_argument("long", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
state = args.output / "watcher.json"
short_done = args.short / "complete.json"
try:
    if not short_done.is_file():
        with open(f"/proc/{args.worker_pid}/cmdline", "rb") as handle:
            cmdline = handle.read()
        if b"sheraz_followup/run.py" not in cmdline or str(args.short).encode() not in cmdline:
            raise RuntimeError("PID is not the expected short trial process")
        fd = os.pidfd_open(args.worker_pid)
        try:
            save(state, {"status": "watching_short_campaign", "worker_pid": args.worker_pid})
            print("Watching short campaign", flush=True)
            select.select([fd], [], [])
        finally:
            os.close(fd)
    short = collect(args.short, args.output, "short")
    save(state, {"status": "running_long_campaign", "short": short})
    print("Short campaign audited; starting long single-host trace trials", flush=True)
    with (args.output / "long.log").open("a", encoding="utf-8") as log:
        subprocess.run([sys.executable, "-u", str(Path(__file__).with_name("run_long.py")), str(args.long)],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    long = collect(args.long, args.output, "long")
    save(state, {"status": "complete", "short": short, "long": long})
    print("Both campaign archives are ready", flush=True)
except Exception as error:
    prior = json.loads(state.read_text()) if state.exists() else {}
    save(state, {**prior, "status": "failed", "previous_status": prior.get("status"),
                 "error": f"{type(error).__name__}: {error}"})
    raise
