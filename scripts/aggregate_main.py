#!/usr/bin/env python3
"""Create per-configuration summaries, overall algorithm means and paired tests."""
import argparse
from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats

METRICS=['PDR_pct','rtt_mean_ms','throughput_bps','avg_energy_consumed','routing_overhead_ratio','pqc_avg_sign_us','pqc_avg_verify_us']

def ci(values):
    x=pd.to_numeric(pd.Series(values),errors='coerce').dropna().to_numpy(float)
    n=len(x)
    if n==0: return np.nan,np.nan,np.nan,np.nan
    mean=float(np.mean(x)); sd=float(np.std(x,ddof=1)) if n>1 else np.nan
    if n<2: return mean,sd,np.nan,np.nan
    margin=float(stats.t.ppf(.975,n-1)*stats.sem(x))
    return mean,sd,mean-margin,mean+margin

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--input',default='results/analysis/main_per_repetition.csv'); ap.add_argument('--output-dir',default='results/analysis')
    a=ap.parse_args(); df=pd.read_csv(a.input); out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)
    df=df[df['scenario'].isin(['ScenarioA','ScenarioB','ScenarioC'])].copy()
    cfg=[]
    for (config,scenario,level,crypto),g in df.groupby(['config','scenario','level','crypto'],dropna=False):
        row={'config':config,'scenario':scenario,'level':level,'crypto':crypto,'n':len(g)}
        for m in METRICS:
            mean,sd,lo,hi=ci(g[m]); row.update({m+'_mean':mean,m+'_sd':sd,m+'_lo':lo,m+'_hi':hi})
        cfg.append(row)
    per=pd.DataFrame(cfg).sort_values(['scenario','level','crypto']); per.to_csv(out/'per_configuration_summary.csv',index=False)
    crypto_order=['ECDSA','ML-DSA-44','ML-DSA-65']; overall=[]
    for crypto,g in per.groupby('crypto'):
        row={'crypto':crypto,'n_configs':len(g)}
        for m in METRICS:
            mean,sd,lo,hi=ci(g[m+'_mean']); row.update({m+'_mean':mean,m+'_sd':sd,m+'_lo':lo,m+'_hi':hi})
        overall.append(row)
    pd.DataFrame(overall).to_csv(out/'overall_algorithm_summary.csv',index=False)
    tests=[]; pairs=[('ECDSA','ML-DSA-44'),('ECDSA','ML-DSA-65'),('ML-DSA-44','ML-DSA-65')]
    for left,right in pairs:
        aa=per[per.crypto==left].set_index(['scenario','level']).sort_index()
        bb=per[per.crypto==right].set_index(['scenario','level']).sort_index()
        common=aa.index.intersection(bb.index)
        for m in METRICS:
            x=aa.loc[common,m+'_mean'].astype(float); y=bb.loc[common,m+'_mean'].astype(float)
            valid=x.notna() & y.notna(); x=x[valid]; y=y[valid]
            if len(x)>=2: t,p=stats.ttest_rel(x,y,nan_policy='omit')
            else: t,p=np.nan,np.nan
            tests.append({'comparison':f'{left} vs {right}','metric':m,'n_pairs':len(x),'mean_left':x.mean(),'mean_right':y.mean(),'mean_difference_left_minus_right':(x-y).mean(),'t_stat':t,'p_value':p,'significant_p05':bool(p<.05) if pd.notna(p) else False})
    pd.DataFrame(tests).to_csv(out/'paired_t_tests.csv',index=False)
    print(f'Wrote summaries for {len(per)} configurations; per-algorithm summaries and paired tests in {out}')
if __name__=='__main__': main()
