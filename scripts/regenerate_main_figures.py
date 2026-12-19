#!/usr/bin/env python3
"""Regenerate the principal main-experiment figures from the 390-run dataset."""
from pathlib import Path
import argparse
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--input-dir",default="results/analysis")
 p.add_argument("--output-dir",default="results/analysis/figures")
 a=p.parse_args()
 src=Path(a.input_dir); out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
 per=pd.read_csv(src/"per_configuration_summary.csv")
 overall=pd.read_csv(src/"overall_algorithm_summary.csv")
 colors={"ECDSA":"#1f77b4","ML-DSA-44":"#2ca02c","ML-DSA-65":"#d62728"}
 order=["ECDSA","ML-DSA-44","ML-DSA-65"]
 specs=[
  ("ScenarioA","PDR_pct","Node density (nodes)","PDR (%)","fig1_pdr_vs_density.png"),
  ("ScenarioB","PDR_pct","Mobility speed (m/s)","PDR (%)","fig2_pdr_vs_mobility.png"),
  ("ScenarioC","PDR_pct","Traffic rate (packets/s)","PDR (%)","fig3_pdr_vs_traffic.png"),
  ("ScenarioA","rtt_mean_ms","Node density (nodes)","Mean RTT (ms)","fig4_rtt_vs_density.png"),
  ("ScenarioA","avg_energy_consumed","Node density (nodes)","Energy consumed (J/node)","fig5_energy_vs_density.png"),
  ("ScenarioA","throughput_bps","Node density (nodes)","Throughput (bps)","fig6_throughput_vs_density.png"),
  ("ScenarioA","routing_overhead_ratio","Node density (nodes)","Routing overhead (control packets / delivered ping)","fig7_routing_overhead_vs_density.png")
 ]
 for scenario,metric,xlab,ylab,name in specs:
  sub=per[per.scenario==scenario].copy()
  sub["x"]=pd.to_numeric(sub.level,errors="coerce")
  fig,ax=plt.subplots(figsize=(8,5))
  for alg in order:
   g=sub[sub.crypto==alg].sort_values("x")
   if g.empty:continue
   y=g[metric+"_mean"].to_numpy(float)
   lo=g[metric+"_lo"].to_numpy(float);hi=g[metric+"_hi"].to_numpy(float)
   mask=np.isfinite(y)&np.isfinite(lo)&np.isfinite(hi)
   if mask.any():
    ax.errorbar(g.loc[mask,"x"],y[mask],yerr=np.vstack([y[mask]-lo[mask],hi[mask]-y[mask]]),
      marker="o",capsize=4,label=alg,color=colors[alg])
  ax.set_xlabel(xlab);ax.set_ylabel(ylab);ax.set_title(f"{ylab} vs {xlab}")
  ax.grid(True,alpha=.25);ax.legend();fig.tight_layout();fig.savefig(out/name,dpi=180);plt.close(fig)
 # Overall signing/verification timing
 fig,ax=plt.subplots(figsize=(8,5));x=np.arange(len(order));w=.36
 means=[]
 for alg in order:
  row=overall[overall.crypto==alg].iloc[0]
  means.append((row["pqc_avg_sign_us_mean"],row["pqc_avg_verify_us_mean"]))
 ax.bar(x-w/2,[v[0] for v in means],w,label="Sign")
 ax.bar(x+w/2,[v[1] for v in means],w,label="Verify")
 ax.set_xticks(x,order);ax.set_ylabel("Mean execution time (µs)");ax.set_title("Cryptographic operation timing")
 ax.grid(True,axis="y",alpha=.25);ax.legend();fig.tight_layout();fig.savefig(out/"fig8_crypto_timing.png",dpi=180);plt.close(fig)
 # Quantum-security/PDR trade-off.
 fig,ax=plt.subplots(figsize=(8,5));bits={"ECDSA":0,"ML-DSA-44":128,"ML-DSA-65":192}
 for alg in order:
  row=overall[overall.crypto==alg].iloc[0]
  ax.scatter(bits[alg],row["PDR_pct_mean"],s=100,label=alg,color=colors[alg])
  ax.annotate(alg,(bits[alg],row["PDR_pct_mean"]),xytext=(6,6),textcoords="offset points")
 ax.set_xlabel("Quantum security level (bits)");ax.set_ylabel("PDR (%)");ax.set_title("Security-performance trade-off")
 ax.set_xticks([0,128,192]);ax.grid(True,alpha=.25);ax.legend();fig.tight_layout();fig.savefig(out/"fig9_security_pdr_tradeoff.png",dpi=180);plt.close(fig)
 # Pareto plot.
 fig,ax=plt.subplots(figsize=(8,5))
 for alg in order:
  row=overall[overall.crypto==alg].iloc[0]
  ax.scatter(row["rtt_mean_ms_mean"],row["PDR_pct_mean"],s=100,label=alg,color=colors[alg])
  ax.annotate(alg,(row["rtt_mean_ms_mean"],row["PDR_pct_mean"]),xytext=(6,6),textcoords="offset points")
 ax.set_xlabel("Mean RTT (ms)");ax.set_ylabel("PDR (%)");ax.set_title("PDR-delay trade-off")
 ax.grid(True,alpha=.25);ax.legend();fig.tight_layout();fig.savefig(out/"fig10_pdr_rtt_pareto.png",dpi=180);plt.close(fig)
 print(f"Generated 10 main-experiment figures in {out}")
if __name__=="__main__":main()
