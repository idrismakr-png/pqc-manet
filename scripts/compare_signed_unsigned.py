#!/usr/bin/env python3
"""Compare newly aggregated signed AODV to the unsigned reference runs.

The unsigned baseline contains 11 physical conditions. The signed experiment
has 13 scenario/level pairs because the common 50-node/10-m/s/4-pkt/s reference
condition appears once in each scenario. Therefore ScenarioB_10 and
ScenarioC_04 both map to the single unsigned ScenarioA_50 run.
"""
from pathlib import Path
import argparse
import pandas as pd

METRICS={
 "PDR_pct":"PDR_pct",
 "rtt_mean_ms":"mean_rtt_ms",
 "throughput_bps":"throughput_bps",
 "avg_energy_consumed":"energy_j_per_node",
 "routing_overhead_ratio":"routing_overhead_ratio"
}
def baseline_key(scenario,level):
    lv=str(level).zfill(2)
    if scenario=="ScenarioA": return f"Unsigned_ScenarioA_{int(level)}"
    if scenario=="ScenarioB":
        if int(level)==10:return "Unsigned_ScenarioA_50"
        return f"Unsigned_ScenarioB_{lv}"
    if scenario=="ScenarioC":
        if int(level)==4:return "Unsigned_ScenarioA_50"
        return f"Unsigned_ScenarioC_{lv}"
    raise ValueError(f"Unknown scenario {scenario}")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--signed",default="results/analysis/per_configuration_summary.csv")
    ap.add_argument("--unsigned",default="results/analysis/unsigned_configuration_summary.csv")
    ap.add_argument("--output",default="results/analysis/signed_vs_unsigned_comparison.csv")
    a=ap.parse_args()
    signed=pd.read_csv(a.signed)
    unsigned=pd.read_csv(a.unsigned).set_index("config")
    rows=[]
    for _,r in signed.iterrows():
        base=baseline_key(r["scenario"],r["level"])
        if base not in unsigned.index:raise SystemExit(f"Missing unsigned condition {base}")
        b=unsigned.loc[base]
        for algorithm_metric,baseline_metric in METRICS.items():
            signed_value=r[algorithm_metric+"_mean"]
            unsigned_value=b[baseline_metric+"_mean"]
            rows.append({
                "scenario":r["scenario"],"level":r["level"],"crypto":r["crypto"],
                "unsigned_config":base,"metric":algorithm_metric,
                "signed_mean":signed_value,"unsigned_mean":unsigned_value,
                "signed_minus_unsigned":signed_value-unsigned_value,
                "relative_change_pct":(signed_value-unsigned_value)/unsigned_value*100 if unsigned_value else None
            })
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(out,index=False)
    print(f"Wrote {len(rows)} signed-vs-unsigned comparison rows to {out}")
if __name__=="__main__":main()
