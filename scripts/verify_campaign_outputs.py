#!/usr/bin/env python3
"""Fail the campaign if any expected .sca or successful per-run log is missing."""
from pathlib import Path
import re

root=Path(__file__).resolve().parents[1]
def config_names(path):
    return re.findall(r'^\[Config\s+([^\]]+)\]',(root/path).read_text(),re.M)

def check(folder, configs, reps, label):
    base=root/folder
    missing=[]
    for config in configs:
        for rep in range(1,reps+1):
            sca=base/config/f"{config}_rep{rep}.sca"
            log=base/config/f"{config}_rep{rep}.log"
            if not sca.is_file() or sca.stat().st_size==0:
                missing.append(f"missing/empty scalar: {sca}")
                continue
            if not log.is_file() or log.stat().st_size==0:
                missing.append(f"missing/empty log: {log}")
                continue
            tail="\n".join(log.read_text(errors="replace").splitlines()[-20:])
            if "End." not in tail:
                missing.append(f"simulation log does not end normally: {log}")
            if "<!> Error:" in log.read_text(errors="replace"):
                missing.append(f"simulation reported an error: {log}")
    if missing:
        raise SystemExit(f"{label}: {len(missing)} incomplete/failed outputs; first: {missing[:8]}")
    print(f"PASS: {label} = {len(configs)} x {reps} = {len(configs)*reps} successful runs")

main=check("results/main_authenticated/raw",config_names("simulations/scenarios.ini"),10,"main authenticated")
unsigned=check("results/unsigned_aodv/raw",config_names("simulations/unsigned_aodv.ini"),10,"unsigned baseline")
high=check("results/high_bandwidth_50mbps/raw",config_names("simulations/high_bandwidth_50mbps.ini"),3,"high bandwidth")
print("PASS: complete full-simulation workload = 512 successful network runs.")
