#!/usr/bin/env python3
"""Aggregate the exact 390-run authenticated AODV dataset as in Appendix C."""
import argparse
from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats

METRICS=[
    "PDR_pct",
    "rtt_mean_ms",
    "throughput_bps",
    "avg_energy_consumed",
    "routing_overhead_ratio",
    "pqc_avg_sign_us",
    "pqc_avg_verify_us",
]
ALGORITHMS=["ECDSA","ML-DSA-44","ML-DSA-65"]

def ci(values):
    x=pd.to_numeric(pd.Series(values),errors="coerce").dropna().to_numpy(float)
    n=len(x)
    if n==0:
        return np.nan,np.nan,np.nan,np.nan
    mean=float(np.mean(x))
    sd=float(np.std(x,ddof=1)) if n>1 else np.nan
    if n<2:
        return mean,sd,np.nan,np.nan
    margin=float(stats.t.ppf(0.975,n-1)*stats.sem(x))
    return mean,sd,mean-margin,mean+margin

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",default="results/analysis/main_per_repetition.csv")
    ap.add_argument("--output-dir",default="results/analysis")
    ap.add_argument("--allow-partial",action="store_true",
                    help="permit smoke-test data; skip full-campaign cardinality checks")
    args=ap.parse_args()

    df=pd.read_csv(args.input)
    df=df[df["scenario"].isin(["ScenarioA","ScenarioB","ScenarioC"])].copy()
    if not args.allow_partial:
        if len(df)!=390:
            raise SystemExit(f"Expected 390 authenticated repetitions; found {len(df)}")
        if df["config"].nunique()!=39:
            raise SystemExit(f"Expected 39 authenticated configurations; found {df['config'].nunique()}")
        counts=df.groupby("config").size()
        bad=counts[counts!=10]
        if not bad.empty:
            raise SystemExit(f"Every authenticated configuration needs 10 repetitions; invalid: {bad.to_dict()}")
        for algorithm in ALGORITHMS:
            alg=df[df["crypto"]==algorithm]
            if alg["config"].nunique()!=13:
                raise SystemExit(f"{algorithm}: expected 13 configurations; found {alg['config'].nunique()}")
            pairs=alg[["scenario","level"]].drop_duplicates()
            if len(pairs)!=13:
                raise SystemExit(f"{algorithm}: expected 13 unique scenario/level pairs; found {len(pairs)}")
        if set(df["crypto"].dropna().unique())!=set(ALGORITHMS):
            raise SystemExit("Authenticated dataset must contain ECDSA, ML-DSA-44 and ML-DSA-65 only")

    out=Path(args.output_dir)
    out.mkdir(parents=True,exist_ok=True)

    cfg=[]
    for (config,scenario,level,crypto),g in df.groupby(
        ["config","scenario","level","crypto"],dropna=False
    ):
        row={"config":config,"scenario":scenario,"level":level,"crypto":crypto,"n":len(g)}
        for metric in METRICS:
            mean,sd,lo,hi=ci(g[metric])
            row.update({
                metric+"_mean":mean,
                metric+"_sd":sd,
                metric+"_lo":lo,
                metric+"_hi":hi,
            })
        cfg.append(row)
    per=pd.DataFrame(cfg).sort_values(["scenario","level","crypto"])
    per.to_csv(out/"per_configuration_summary.csv",index=False)

    overall=[]
    for algorithm in ALGORITHMS:
        group=per[per.crypto==algorithm]
        row={"crypto":algorithm,"n_configs":len(group)}
        for metric in METRICS:
            # Stage 3 deliberately uses the 13 configuration means, not 130 reps.
            mean,sd,lo,hi=ci(group[metric+"_mean"])
            row.update({
                metric+"_mean":mean,
                metric+"_sd":sd,
                metric+"_lo":lo,
                metric+"_hi":hi,
            })
        overall.append(row)
    overall_df=pd.DataFrame(overall)
    overall_df.to_csv(out/"overall_algorithm_summary.csv",index=False)

    tests=[]
    pairs=[
        ("ECDSA","ML-DSA-44"),
        ("ECDSA","ML-DSA-65"),
        ("ML-DSA-44","ML-DSA-65"),
    ]
    for left,right in pairs:
        a=per[per.crypto==left].set_index(["scenario","level"]).sort_index()
        b=per[per.crypto==right].set_index(["scenario","level"]).sort_index()
        common=a.index.intersection(b.index)
        if not args.allow_partial and len(common)!=13:
            raise SystemExit(f"Paired comparison {left} vs {right}: expected 13 matched configurations, found {len(common)}")
        for metric in METRICS:
            x=a.loc[common,metric+"_mean"].astype(float)
            y=b.loc[common,metric+"_mean"].astype(float)
            valid=x.notna() & y.notna()
            x=x[valid]; y=y[valid]
            if len(x)>=2:
                t,p=stats.ttest_rel(x,y,nan_policy="omit")
            else:
                t,p=np.nan,np.nan
            tests.append({
                "comparison":f"{left} vs {right}",
                "metric":metric,
                "n_pairs":len(x),
                "mean_left":x.mean(),
                "mean_right":y.mean(),
                "mean_difference_left_minus_right":(x-y).mean(),
                "t_stat":t,
                "p_value":p,
                "significant_p05":bool(p<0.05) if pd.notna(p) else False,
            })
    pd.DataFrame(tests).to_csv(out/"paired_t_tests.csv",index=False)

    print(f"Wrote per-configuration summaries for {len(per)} groups.")
    print(f"Wrote per-algorithm summaries for {len(overall_df)} algorithms.")
    print(f"Wrote {len(tests)} paired t-test rows.")
    if args.allow_partial:
        print("PARTIAL SMOKE DATASET: full-campaign count checks were explicitly bypassed.")
    else:
        print("PASS: 390 repetitions -> 39 configurations -> 3 algorithms; paired tests use n=13.")
if __name__=="__main__":
    main()
