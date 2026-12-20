#!/usr/bin/env python3
"""Compare fresh main-experiment algorithm means with the dissertation summary.

This comparison is post-analysis only. Reported values are read from
reference_results/ and are never used as inputs to the simulation statistics.
"""
from pathlib import Path
import argparse
import pandas as pd

METRIC_MAP={
    "PDR_pct":"PDR_pct",
    "rtt_mean_ms":"rtt_mean_ms",
    "throughput_bps":"throughput_bps",
    "avg_energy_consumed":"avg_energy_consumed_j_per_node",
    "routing_overhead_ratio":"routing_overhead_ratio",
    "pqc_avg_sign_us":"mean_sign_time_us",
    "pqc_avg_verify_us":"mean_verify_time_us",
}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--fresh",default="results/analysis/overall_algorithm_summary.csv")
    ap.add_argument("--reported",default="reference_results/main_algorithm_summary_reported.csv")
    ap.add_argument("--output",default="results/analysis/fresh_vs_reported_main_summary.csv")
    args=ap.parse_args()
    fresh=pd.read_csv(args.fresh).set_index("crypto")
    reported=pd.read_csv(args.reported).set_index("algorithm")
    rows=[]
    for algorithm in ("ECDSA","ML-DSA-44","ML-DSA-65"):
        if algorithm not in fresh.index or algorithm not in reported.index:
            raise SystemExit(f"Missing algorithm summary for {algorithm}")
        for fresh_metric,reported_metric in METRIC_MAP.items():
            fresh_value=float(fresh.loc[algorithm,fresh_metric+"_mean"])
            reported_value=float(reported.loc[algorithm,reported_metric])
            rows.append({
                "algorithm":algorithm,
                "metric":fresh_metric,
                "fresh_reproduction_mean":fresh_value,
                "dissertation_reported_mean":reported_value,
                "difference_fresh_minus_reported":fresh_value-reported_value,
                "relative_difference_pct":(
                    (fresh_value-reported_value)/reported_value*100
                    if reported_value else None
                ),
            })
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(out,index=False)
    print(f"Wrote {len(rows)} post-analysis reference comparisons to {out}")
    print("Reference data were not used in the simulation or fresh statistical analysis.")
if __name__=="__main__":
    main()
