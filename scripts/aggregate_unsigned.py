#!/usr/bin/env python3
"""Aggregate the 110-run unsigned AODV baseline using 95% Student-t CIs."""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

METRICS=["PDR_pct","rtt_mean_ms","throughput_bps","avg_energy_consumed","routing_overhead_ratio"]
def ci(values):
    x=pd.to_numeric(pd.Series(values),errors="coerce").dropna().to_numpy(float)
    n=len(x)
    if n==0:return np.nan,np.nan,np.nan,np.nan
    mean=float(x.mean());sd=float(x.std(ddof=1)) if n>1 else np.nan
    if n<2:return mean,sd,np.nan,np.nan
    margin=float(stats.t.ppf(.975,n-1)*stats.sem(x))
    return mean,sd,mean-margin,mean+margin

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",default="results/analysis/unsigned_per_repetition.csv")
    ap.add_argument("--output-dir",default="results/analysis")
    a=ap.parse_args()
    df=pd.read_csv(a.input)
    df=df[df.crypto=="Unsigned"].copy()
    if df.config.nunique()!=11 or len(df)!=110:
        raise SystemExit(f"Expected 11 unsigned configs x 10 reps = 110 rows; got {df.config.nunique()} configs and {len(df)} rows")
    rows=[]
    for (config,scenario,level),g in df.groupby(["config","scenario","level"]):
        if len(g)!=10: raise SystemExit(f"{config}: expected 10 repetitions, got {len(g)}")
        row={"config":config,"scenario":scenario,"level":level,"n":len(g)}
        for metric in METRICS:
            mean,sd,lo,hi=ci(g[metric])
            row.update({metric+"_mean":mean,metric+"_sd":sd,metric+"_lo":lo,metric+"_hi":hi})
        rows.append(row)
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).sort_values(["scenario","level"]).to_csv(out/"unsigned_configuration_summary.csv",index=False)
    print(f"Wrote unsigned summary for {len(rows)} configurations.")
if __name__=="__main__":main()
