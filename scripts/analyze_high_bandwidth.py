#!/usr/bin/env python3
"""Separate per-run analysis for the 50 Mbps four-configuration experiment."""
import argparse, csv, re, math
from pathlib import Path
from collections import defaultdict
from extract_simulation_metrics import parse_file

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--input',default='results/high_bandwidth_50mbps/raw'); ap.add_argument('--output',default='results/high_bandwidth_50mbps/analysis/highbw_per_repetition.csv'); a=ap.parse_args()
    rows=[]
    for f in sorted(Path(a.input).rglob('*.sca')):
        m=re.search(r'HighBW50_(ECDSA|MLDSA44|MLDSA65|Unsigned)',f.stem)
        if not m: continue
        crypto={'MLDSA44':'ML-DSA-44','MLDSA65':'ML-DSA-65'}.get(m.group(1),m.group(1))
        rep=re.search(r'rep(\d+)',f.stem)
        rows.append({'file':str(f),'configuration':m.group(0),'crypto':crypto,'rep':int(rep.group(1)) if rep else None,**parse_file(f)})
    if not rows: raise SystemExit(f'No high-bandwidth .sca files found in {a.input}')
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    print(f'Wrote {len(rows)} per-repetition rows to {out}; expected 12 for a complete run.')
if __name__=='__main__': main()
