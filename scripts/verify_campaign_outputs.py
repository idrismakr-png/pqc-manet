#!/usr/bin/env python3
"""Fail the campaign if any expected .sca or successful per-run log is missing."""
from pathlib import Path
import re

root=Path(__file__).resolve().parents[1]
def config_names(path):
    return re.findall(r'^\[Config\s+([^\]]+)\]',(root/path).read_text(),re.M)

def check(folder, configs, reps, label):
    base = root / folder
    expected_sca = {
        Path(config) / f"{config}_rep{rep}.sca"
        for config in configs
        for rep in range(1, reps + 1)
    }
    expected_logs = {
        Path(config) / f"{config}_rep{rep}.log"
        for config in configs
        for rep in range(1, reps + 1)
    }
    actual_sca = {
        path.relative_to(base) for path in base.rglob("*.sca")
    } if base.exists() else set()
    actual_logs = {
        path.relative_to(base) for path in base.rglob("*.log")
    } if base.exists() else set()

    problems = []
    for path in sorted(expected_sca - actual_sca):
        problems.append(f"missing scalar: {base / path}")
    for path in sorted(expected_logs - actual_logs):
        problems.append(f"missing log: {base / path}")
    for path in sorted(actual_sca - expected_sca):
        problems.append(f"unexpected scalar output: {base / path}")
    for path in sorted(actual_logs - expected_logs):
        problems.append(f"unexpected run log: {base / path}")

    for relative in sorted(expected_sca & actual_sca):
        sca = base / relative
        if sca.stat().st_size == 0:
            problems.append(f"empty scalar: {sca}")
    for relative in sorted(expected_logs & actual_logs):
        log = base / relative
        if log.stat().st_size == 0:
            problems.append(f"empty log: {log}")
            continue
        log_text = log.read_text(errors="replace")
        tail = "\n".join(log_text.splitlines()[-20:])
        if "End." not in tail:
            problems.append(f"simulation log does not end normally: {log}")
        if "<!> Error:" in log_text:
            problems.append(f"simulation reported an error: {log}")

    if problems:
        raise SystemExit(
            f"{label}: {len(problems)} incomplete/failed/unexpected outputs; "
            f"first: {problems[:8]}"
        )
    print(
        f"PASS: {label} = {len(configs)} x {reps} = "
        f"{len(configs) * reps} unique successful runs"
    )

main=check("results/main_authenticated/raw",config_names("simulations/scenarios.ini"),10,"main authenticated")
unsigned=check("results/unsigned_aodv/raw",config_names("simulations/unsigned_aodv.ini"),10,"unsigned baseline")
high=check("results/high_bandwidth_50mbps/raw",config_names("simulations/high_bandwidth_50mbps.ini"),3,"high bandwidth")
print("PASS: complete full-simulation workload = 512 successful network runs.")
