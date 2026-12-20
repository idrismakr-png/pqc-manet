#!/usr/bin/env python3
"""Compare fresh 50 Mbps UDP PDR with archived-run reference means."""
from pathlib import Path
import argparse
import pandas as pd

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fresh",default="results/high_bandwidth_50mbps/analysis/highbw_summary_mean_sd.csv")
    p.add_argument("--reported",default="reference_results/high_bandwidth_udp_pdr_reported.csv")
    p.add_argument("--output",default="results/high_bandwidth_50mbps/analysis/fresh_vs_archived_udp_pdr.csv")
    a=p.parse_args()
    fresh=pd.read_csv(a.fresh).set_index("algorithm")
    reported=pd.read_csv(a.reported).set_index("algorithm")
    rows=[]
    for algorithm in ("ECDSA","ML-DSA-44","ML-DSA-65","Unsigned"):
        if algorithm not in fresh.index or algorithm not in reported.index:
            raise SystemExit(f"Missing algorithm {algorithm} from fresh or archived UDP PDR summary")
        value=float(fresh.loc[algorithm,"udp_pdr_pct_mean"])
        reference=float(reported.loc[algorithm,"udp_pdr_pct"])
        rows.append({
            "algorithm":algorithm,
            "fresh_udp_pdr_pct":value,
            "archived_udp_pdr_pct":reference,
            "difference_percentage_points":value-reference,
            "relative_difference_pct":(value-reference)/reference*100 if reference else None
        })
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(out,index=False)
    print(f"Wrote supplementary 50 Mbps reference comparison to {out}")
    print("Archived values were not used to generate fresh simulation results.")
if __name__=="__main__":
    main()
