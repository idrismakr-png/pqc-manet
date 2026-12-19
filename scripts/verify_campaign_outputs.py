#!/usr/bin/env python3
"""Fail a campaign if any expected simulation repetition is missing."""
from pathlib import Path
import csv, re, sys

root=Path(__file__).resolve().parents[1]
def check(folder, expected_configs, reps, label):
    base=root/folder
    rows=[]
    missing=[]
    for config in expected_configs:
        for rep in range(1,reps+1):
            f=base/config/f"{config}_rep{rep}.sca"
            if not f.is_file() or f.stat().st_size==0: missing.append(str(f))
            else: rows.append(f)
    if missing:
        raise SystemExit(f"{label}: {len(missing)} missing/empty .sca outputs; first: {missing[:5]}")
    print(f"PASS: {label} = {len(rows)} completed .sca files")
    return rows

def config_names(path):
    return re.findall(r'^\[Config\s+([^\]]+)\]',(root/path).read_text(),re.M)
main=check("results/main_authenticated/raw",config_names("simulations/scenarios.ini"),10,"main authenticated")
unsigned=check("results/unsigned_aodv/raw",config_names("simulations/unsigned_aodv.ini"),10,"unsigned baseline")
high=check("results/high_bandwidth_50mbps/raw",config_names("simulations/high_bandwidth_50mbps.ini"),3,"high bandwidth")
if (len(main),len(unsigned),len(high))!=(390,110,12):
    raise SystemExit("Campaign counts do not equal the dissertation workload (390, 110, 12).")
print("PASS: complete full-simulation workload = 512 network runs.")
