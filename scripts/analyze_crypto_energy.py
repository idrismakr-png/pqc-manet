#!/usr/bin/env python3
"""Appendix C.4: derive per-repetition crypto energy from recorded timings."""
from __future__ import annotations
import argparse,csv,re,math
from pathlib import Path
CPU_POWER_W=0.1
PATTERNS={
 "sign_count":re.compile(r"pqc\.totalSignCount"),
 "verify_count":re.compile(r"pqc\.totalVerifyCount"),
 "verify_failures":re.compile(r"pqc\.totalVerifyFailures"),
 "sign_time_us":re.compile(r"pqc\.totalSignTimeUs"),
 "verify_time_us":re.compile(r"pqc\.totalVerifyTimeUs"),
 "recorded_crypto_energy_j":re.compile(r"pqc\.totalCryptoEnergyJ")
}
def main():
 p=argparse.ArgumentParser();p.add_argument("--input",default="results/main_authenticated/raw");p.add_argument("--output",default="results/analysis/crypto_energy_by_repetition.csv");a=p.parse_args()
 files=sorted(Path(a.input).rglob("*.sca"))
 if not files:raise SystemExit(f"No .sca files in {a.input}")
 rows=[]
 for f in files:
  m={k:0.0 for k in PATTERNS}
  for line in f.read_text(errors="replace").splitlines():
   if not line.startswith("scalar "):continue
   parts=line.split()
   if len(parts)<4:continue
   name=parts[2].strip('"')
   try:v=float(parts[3])
   except ValueError:continue
   for k,rx in PATTERNS.items():
    if rx.fullmatch(name):m[k]+=v
  sign=CPU_POWER_W*m["sign_time_us"]/1e6
  verify=CPU_POWER_W*m["verify_time_us"]/1e6
  rep=re.search(r"_rep(\d+)",f.stem)
  rows.append({"sca_file":str(f),"rep":int(rep.group(1)) if rep else None,**m,
    "estimated_sign_energy_j":sign,"estimated_verify_energy_j":verify,
    "estimated_total_crypto_energy_j":sign+verify,
    "recorded_minus_estimated_j":m["recorded_crypto_energy_j"]-(sign+verify)})
 out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
 with out.open("w",newline="") as fp:
  w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 print(f"Analysed {len(rows)} crypto-energy result files -> {out}")
if __name__=="__main__":main()
