#!/usr/bin/env python3
"""Analyse the 50 Mbps multi-traffic runs independently from the 390 main runs.

The archived 50 Mbps output identifies UDP BasicApp (host[1]) and UdpSink
(host[49]) as the traffic source/sink. Accordingly, PDR and throughput below
are UDP-based; RTT remains the PingApp scalar from host[0].
"""
from __future__ import annotations
import argparse, csv, math, re
from pathlib import Path
from collections import defaultdict

NUM=r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
SCALAR=re.compile(rf'^scalar\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s+({NUM})\s*$')
STATISTIC=re.compile(r'^statistic\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s*$')
FIELD=re.compile(rf'^field\s+(\S+)\s+({NUM})\s*$')
CONF=re.compile(r"HighBW50_(ECDSA|MLDSA44|MLDSA65|Unsigned)")
UDP_ACTIVE_DURATION=290.0  # UDP BasicApp runs from 5s to 295s

def parse(path: Path):
    data=defaultdict(list)
    ping_rtt_means_ms=[]
    current_statistic=None
    for line in path.read_text(errors="replace").splitlines():
        line=line.strip()
        stat=STATISTIC.match(line)
        if stat:
            module,quoted,bare=stat.groups()
            name=quoted if quoted is not None else bare
            current_statistic=(module,name)
            continue
        field=FIELD.match(line)
        if field and current_statistic is not None:
            field_name,field_value=field.groups()
            module,name=current_statistic
            if field_name=="mean" and name=="rtt" and module.endswith("app[0]"):
                ping_rtt_means_ms.append(float(field_value)*1000.0)
            continue
        m=SCALAR.match(line)
        if m:
            current_statistic=None
            mod,quoted,bare,value=m.groups()
            data[(mod,quoted if quoted is not None else bare)].append(float(value))

    def get(module,metric):
        vals=data.get((module,metric),[])
        return vals[-1] if vals else math.nan
    def sum_suffix(suffix,metric):
        return sum(vals[-1] for (module,name),vals in data.items()
                   if module.endswith(suffix) and name==metric)

    ping="AODVNetwork.host[0].app[0]"
    src="AODVNetwork.host[1].app[0]"
    dst="AODVNetwork.host[49].app[0]"
    pings=get(ping,"Pings sent")
    ping_rx=get(ping,"pingRxSeq:count")
    rtt_scalar=get(ping,"rttMeanMs")
    if math.isfinite(rtt_scalar):
        rtt=rtt_scalar
    elif ping_rtt_means_ms:
        rtt=sum(ping_rtt_means_ms)/len(ping_rtt_means_ms)
    else:
        rtt=get(ping,"rtt:mean")*1000.0

    udp_sent=get(src,"packetSent:count")
    udp_rx=get(dst,"packetReceived:count")
    udp_bytes=get(dst,"packetReceived:sum(packetBytes)")
    residual=[v[-1] for (m,n),v in data.items() if m.endswith(".energyStorage") and n=="residualEnergyCapacity:last"]
    energy=100.0-sum(residual)/len(residual) if residual else math.nan
    rq=sum_suffix(".aodv","routing.totalRreqSent")
    rp=sum_suffix(".aodv","routing.totalRrepSent")
    re_=sum_suffix(".aodv","routing.totalRerrSent")
    sc=sum_suffix(".aodv","pqc.totalSignCount")
    vc=sum_suffix(".aodv","pqc.totalVerifyCount")
    vf=sum_suffix(".aodv","pqc.totalVerifyFailures")
    st=sum_suffix(".aodv","pqc.totalSignTimeUs")
    vt=sum_suffix(".aodv","pqc.totalVerifyTimeUs")
    ce=sum_suffix(".aodv","pqc.totalCryptoEnergyJ")
    return {
      "ping_sent":pings,"ping_received":ping_rx,
      "ping_pdr_pct":100*ping_rx/pings if pings and not math.isnan(pings) else math.nan,
      "rtt_mean_ms":rtt,
      "udp_sent":udp_sent,"udp_received":udp_rx,
      "udp_pdr_pct":100*udp_rx/udp_sent if udp_sent and not math.isnan(udp_sent) else math.nan,
      "udp_received_bytes":udp_bytes,
      "udp_throughput_kbps":udp_bytes*8/UDP_ACTIVE_DURATION/1000 if not math.isnan(udp_bytes) else math.nan,
      "avg_energy_consumed_j_per_node":energy,"energy_nodes_sampled":len(residual),
      "routing_rreq_sent":rq,"routing_rrep_sent":rp,"routing_rerr_sent":re_,
      "routing_overhead_ratio_per_delivered_udp_packet":(rq+rp+re_)/udp_rx if udp_rx and not math.isnan(udp_rx) else math.nan,
      "pqc_sign_count":sc,"pqc_verify_count":vc,"pqc_verify_failures":vf,
      "pqc_total_sign_time_us":st,"pqc_total_verify_time_us":vt,
      "pqc_avg_sign_us":st/sc if sc else math.nan,
      "pqc_avg_verify_us":vt/vc if vc else math.nan,
      "pqc_total_crypto_energy_j":ce
    }

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",default="results/high_bandwidth_50mbps/raw")
    ap.add_argument("--output-dir",default="results/high_bandwidth_50mbps/analysis")
    ap.add_argument("--allow-partial",action="store_true",help="permit incomplete data for a smoke test")
    a=ap.parse_args()
    base=Path(a.input)
    files=sorted(base.glob("HighBW50_*/HighBW50_*.sca"))
    rows=[]
    for f in files:
        m=CONF.search(f.stem)
        if not m: continue
        key=m.group(1)
        algorithm={"MLDSA44":"ML-DSA-44","MLDSA65":"ML-DSA-65"}.get(key,key)
        rep=re.search(r"_rep(\d+)",f.stem)
        if not rep: continue
        metrics=parse(f)
        if metrics["energy_nodes_sampled"] != 50:
            raise SystemExit(f"{f}: expected 50 final energy samples, found {metrics['energy_nodes_sampled']}")
        if not math.isfinite(metrics["udp_pdr_pct"]) or not (0.0 <= metrics["udp_pdr_pct"] <= 100.0):
            raise SystemExit(f"{f}: invalid UDP PDR")
        if metrics["udp_received"] <= 0:
            raise SystemExit(f"{f}: no UDP packets received")
        if metrics["rtt_mean_ms"] is None or not math.isfinite(metrics["rtt_mean_ms"]):
            raise SystemExit(f"{f}: PingApp RTT statistic is missing")
        rows.append({"sca_file":str(f),"configuration":f"HighBW50_{key}",
                     "algorithm":algorithm,"rep":int(rep.group(1)),**metrics})
    expected={(k,r) for k in ("ECDSA","MLDSA44","MLDSA65","Unsigned") for r in (1,2,3)}
    observed={(x["configuration"].replace("HighBW50_",""),x["rep"]) for x in rows}
    missing=sorted(expected-observed)
    if not rows: raise SystemExit(f"No high-bandwidth .sca files under {base}")
    if missing and not a.allow_partial: raise SystemExit(f"Expected 12 runs; missing {missing}")
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    with (out/"highbw_per_repetition.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    metrics=[k for k in rows[0] if k not in ("sca_file","configuration","algorithm","rep")]
    summary=[]
    for algo in ("ECDSA","ML-DSA-44","ML-DSA-65","Unsigned"):
        group=[x for x in rows if x["algorithm"]==algo]
        if not group: continue
        item={"algorithm":algo,"n_repetitions":len(group)}
        for metric in metrics:
            vals=[float(x[metric]) for x in group if x[metric] is not None and math.isfinite(float(x[metric]))]
            item[metric+"_mean"]=sum(vals)/len(vals) if vals else math.nan
            item[metric+"_sd"]=(sum((v-item[metric+"_mean"])**2 for v in vals)/(len(vals)-1))**0.5 if len(vals)>1 else math.nan
        summary.append(item)
    with (out/"highbw_summary_mean_sd.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    print(f"Saved {len(rows)} high-bandwidth replications to {out}")
    if missing: print(f"PARTIAL smoke dataset; {len(missing)} of 12 replications missing: {missing}")
    else: print("PASS: 4 configurations x 3 repetitions = 12 runs")
if __name__=="__main__": main()
)
STATISTIC=re.compile(r'^statistic\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s*
CONF=re.compile(r"HighBW50_(ECDSA|MLDSA44|MLDSA65|Unsigned)")
UDP_ACTIVE_DURATION=290.0  # UDP BasicApp runs from 5s to 295s

def parse(path: Path):
    data=defaultdict(list)
    for line in path.read_text(errors="replace").splitlines():
        m=SCALAR.match(line.strip())
        if m:
            mod,quoted,bare,value=m.groups()
            data[(mod,quoted if quoted is not None else bare)].append(float(value))
    def get(module,metric):
        vals=data.get((module,metric),[])
        return vals[-1] if vals else math.nan
    def sum_suffix(suffix,metric):
        return sum(vals[-1] for (module,name),vals in data.items()
                   if module.endswith(suffix) and name==metric)
    ping="AODVNetwork.host[0].app[0]"
    src="AODVNetwork.host[1].app[0]"
    dst="AODVNetwork.host[49].app[0]"
    pings=get(ping,"Pings sent")
    ping_rx=get(ping,"pingRxSeq:count")
    rtt=get(ping,"rttMeanMs")
    udp_sent=get(src,"packetSent:count")
    udp_rx=get(dst,"packetReceived:count")
    udp_bytes=get(dst,"packetReceived:sum(packetBytes)")
    residual=[v[-1] for (m,n),v in data.items() if m.endswith(".energyStorage") and n=="residualEnergyCapacity:last"]
    energy=100.0-sum(residual)/len(residual) if residual else math.nan
    rq=sum_suffix(".aodv","routing.totalRreqSent")
    rp=sum_suffix(".aodv","routing.totalRrepSent")
    re_=sum_suffix(".aodv","routing.totalRerrSent")
    sc=sum_suffix(".aodv","pqc.totalSignCount")
    vc=sum_suffix(".aodv","pqc.totalVerifyCount")
    vf=sum_suffix(".aodv","pqc.totalVerifyFailures")
    st=sum_suffix(".aodv","pqc.totalSignTimeUs")
    vt=sum_suffix(".aodv","pqc.totalVerifyTimeUs")
    ce=sum_suffix(".aodv","pqc.totalCryptoEnergyJ")
    return {
      "ping_sent":pings,"ping_received":ping_rx,
      "ping_pdr_pct":100*ping_rx/pings if pings and not math.isnan(pings) else math.nan,
      "rtt_mean_ms":rtt,
      "udp_sent":udp_sent,"udp_received":udp_rx,
      "udp_pdr_pct":100*udp_rx/udp_sent if udp_sent and not math.isnan(udp_sent) else math.nan,
      "udp_received_bytes":udp_bytes,
      "udp_throughput_kbps":udp_bytes*8/UDP_ACTIVE_DURATION/1000 if not math.isnan(udp_bytes) else math.nan,
      "avg_energy_consumed_j_per_node":energy,"energy_nodes_sampled":len(residual),
      "routing_rreq_sent":rq,"routing_rrep_sent":rp,"routing_rerr_sent":re_,
      "routing_overhead_ratio_per_delivered_udp_packet":(rq+rp+re_)/udp_rx if udp_rx and not math.isnan(udp_rx) else math.nan,
      "pqc_sign_count":sc,"pqc_verify_count":vc,"pqc_verify_failures":vf,
      "pqc_total_sign_time_us":st,"pqc_total_verify_time_us":vt,
      "pqc_avg_sign_us":st/sc if sc else math.nan,
      "pqc_avg_verify_us":vt/vc if vc else math.nan,
      "pqc_total_crypto_energy_j":ce
    }

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",default="results/high_bandwidth_50mbps/raw")
    ap.add_argument("--output-dir",default="results/high_bandwidth_50mbps/analysis")
    ap.add_argument("--allow-partial",action="store_true",help="permit incomplete data for a smoke test")
    a=ap.parse_args()
    base=Path(a.input)
    files=sorted(base.glob("HighBW50_*/HighBW50_*.sca"))
    rows=[]
    for f in files:
        m=CONF.search(f.stem)
        if not m: continue
        key=m.group(1)
        algorithm={"MLDSA44":"ML-DSA-44","MLDSA65":"ML-DSA-65"}.get(key,key)
        rep=re.search(r"_rep(\d+)",f.stem)
        if not rep: continue
        metrics=parse(f)
        if metrics["energy_nodes_sampled"] != 50:
            raise SystemExit(f"{f}: expected 50 final energy samples, found {metrics['energy_nodes_sampled']}")
        if not math.isfinite(metrics["udp_pdr_pct"]) or not (0.0 <= metrics["udp_pdr_pct"] <= 100.0):
            raise SystemExit(f"{f}: invalid UDP PDR")
        if metrics["udp_received"] <= 0:
            raise SystemExit(f"{f}: no UDP packets received")
        if metrics["rtt_mean_ms"] is None or not math.isfinite(metrics["rtt_mean_ms"]):
            raise SystemExit(f"{f}: PingApp RTT statistic is missing")
        rows.append({"sca_file":str(f),"configuration":f"HighBW50_{key}",
                     "algorithm":algorithm,"rep":int(rep.group(1)),**metrics})
    expected={(k,r) for k in ("ECDSA","MLDSA44","MLDSA65","Unsigned") for r in (1,2,3)}
    observed={(x["configuration"].replace("HighBW50_",""),x["rep"]) for x in rows}
    missing=sorted(expected-observed)
    if not rows: raise SystemExit(f"No high-bandwidth .sca files under {base}")
    if missing and not a.allow_partial: raise SystemExit(f"Expected 12 runs; missing {missing}")
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    with (out/"highbw_per_repetition.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    metrics=[k for k in rows[0] if k not in ("sca_file","configuration","algorithm","rep")]
    summary=[]
    for algo in ("ECDSA","ML-DSA-44","ML-DSA-65","Unsigned"):
        group=[x for x in rows if x["algorithm"]==algo]
        if not group: continue
        item={"algorithm":algo,"n_repetitions":len(group)}
        for metric in metrics:
            vals=[float(x[metric]) for x in group if x[metric] is not None and math.isfinite(float(x[metric]))]
            item[metric+"_mean"]=sum(vals)/len(vals) if vals else math.nan
            item[metric+"_sd"]=(sum((v-item[metric+"_mean"])**2 for v in vals)/(len(vals)-1))**0.5 if len(vals)>1 else math.nan
        summary.append(item)
    with (out/"highbw_summary_mean_sd.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    print(f"Saved {len(rows)} high-bandwidth replications to {out}")
    if missing: print(f"PARTIAL smoke dataset; {len(missing)} of 12 replications missing: {missing}")
    else: print("PASS: 4 configurations x 3 repetitions = 12 runs")
if __name__=="__main__": main()
)
FIELD=re.compile(rf'^field\s+(\S+)\s+({NUM})\s*
CONF=re.compile(r"HighBW50_(ECDSA|MLDSA44|MLDSA65|Unsigned)")
UDP_ACTIVE_DURATION=290.0  # UDP BasicApp runs from 5s to 295s

def parse(path: Path):
    data=defaultdict(list)
    for line in path.read_text(errors="replace").splitlines():
        m=SCALAR.match(line.strip())
        if m:
            mod,quoted,bare,value=m.groups()
            data[(mod,quoted if quoted is not None else bare)].append(float(value))
    def get(module,metric):
        vals=data.get((module,metric),[])
        return vals[-1] if vals else math.nan
    def sum_suffix(suffix,metric):
        return sum(vals[-1] for (module,name),vals in data.items()
                   if module.endswith(suffix) and name==metric)
    ping="AODVNetwork.host[0].app[0]"
    src="AODVNetwork.host[1].app[0]"
    dst="AODVNetwork.host[49].app[0]"
    pings=get(ping,"Pings sent")
    ping_rx=get(ping,"pingRxSeq:count")
    rtt=get(ping,"rttMeanMs")
    udp_sent=get(src,"packetSent:count")
    udp_rx=get(dst,"packetReceived:count")
    udp_bytes=get(dst,"packetReceived:sum(packetBytes)")
    residual=[v[-1] for (m,n),v in data.items() if m.endswith(".energyStorage") and n=="residualEnergyCapacity:last"]
    energy=100.0-sum(residual)/len(residual) if residual else math.nan
    rq=sum_suffix(".aodv","routing.totalRreqSent")
    rp=sum_suffix(".aodv","routing.totalRrepSent")
    re_=sum_suffix(".aodv","routing.totalRerrSent")
    sc=sum_suffix(".aodv","pqc.totalSignCount")
    vc=sum_suffix(".aodv","pqc.totalVerifyCount")
    vf=sum_suffix(".aodv","pqc.totalVerifyFailures")
    st=sum_suffix(".aodv","pqc.totalSignTimeUs")
    vt=sum_suffix(".aodv","pqc.totalVerifyTimeUs")
    ce=sum_suffix(".aodv","pqc.totalCryptoEnergyJ")
    return {
      "ping_sent":pings,"ping_received":ping_rx,
      "ping_pdr_pct":100*ping_rx/pings if pings and not math.isnan(pings) else math.nan,
      "rtt_mean_ms":rtt,
      "udp_sent":udp_sent,"udp_received":udp_rx,
      "udp_pdr_pct":100*udp_rx/udp_sent if udp_sent and not math.isnan(udp_sent) else math.nan,
      "udp_received_bytes":udp_bytes,
      "udp_throughput_kbps":udp_bytes*8/UDP_ACTIVE_DURATION/1000 if not math.isnan(udp_bytes) else math.nan,
      "avg_energy_consumed_j_per_node":energy,"energy_nodes_sampled":len(residual),
      "routing_rreq_sent":rq,"routing_rrep_sent":rp,"routing_rerr_sent":re_,
      "routing_overhead_ratio_per_delivered_udp_packet":(rq+rp+re_)/udp_rx if udp_rx and not math.isnan(udp_rx) else math.nan,
      "pqc_sign_count":sc,"pqc_verify_count":vc,"pqc_verify_failures":vf,
      "pqc_total_sign_time_us":st,"pqc_total_verify_time_us":vt,
      "pqc_avg_sign_us":st/sc if sc else math.nan,
      "pqc_avg_verify_us":vt/vc if vc else math.nan,
      "pqc_total_crypto_energy_j":ce
    }

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",default="results/high_bandwidth_50mbps/raw")
    ap.add_argument("--output-dir",default="results/high_bandwidth_50mbps/analysis")
    ap.add_argument("--allow-partial",action="store_true",help="permit incomplete data for a smoke test")
    a=ap.parse_args()
    base=Path(a.input)
    files=sorted(base.glob("HighBW50_*/HighBW50_*.sca"))
    rows=[]
    for f in files:
        m=CONF.search(f.stem)
        if not m: continue
        key=m.group(1)
        algorithm={"MLDSA44":"ML-DSA-44","MLDSA65":"ML-DSA-65"}.get(key,key)
        rep=re.search(r"_rep(\d+)",f.stem)
        if not rep: continue
        metrics=parse(f)
        if metrics["energy_nodes_sampled"] != 50:
            raise SystemExit(f"{f}: expected 50 final energy samples, found {metrics['energy_nodes_sampled']}")
        if not math.isfinite(metrics["udp_pdr_pct"]) or not (0.0 <= metrics["udp_pdr_pct"] <= 100.0):
            raise SystemExit(f"{f}: invalid UDP PDR")
        if metrics["udp_received"] <= 0:
            raise SystemExit(f"{f}: no UDP packets received")
        if metrics["rtt_mean_ms"] is None or not math.isfinite(metrics["rtt_mean_ms"]):
            raise SystemExit(f"{f}: PingApp RTT statistic is missing")
        rows.append({"sca_file":str(f),"configuration":f"HighBW50_{key}",
                     "algorithm":algorithm,"rep":int(rep.group(1)),**metrics})
    expected={(k,r) for k in ("ECDSA","MLDSA44","MLDSA65","Unsigned") for r in (1,2,3)}
    observed={(x["configuration"].replace("HighBW50_",""),x["rep"]) for x in rows}
    missing=sorted(expected-observed)
    if not rows: raise SystemExit(f"No high-bandwidth .sca files under {base}")
    if missing and not a.allow_partial: raise SystemExit(f"Expected 12 runs; missing {missing}")
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    with (out/"highbw_per_repetition.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    metrics=[k for k in rows[0] if k not in ("sca_file","configuration","algorithm","rep")]
    summary=[]
    for algo in ("ECDSA","ML-DSA-44","ML-DSA-65","Unsigned"):
        group=[x for x in rows if x["algorithm"]==algo]
        if not group: continue
        item={"algorithm":algo,"n_repetitions":len(group)}
        for metric in metrics:
            vals=[float(x[metric]) for x in group if x[metric] is not None and math.isfinite(float(x[metric]))]
            item[metric+"_mean"]=sum(vals)/len(vals) if vals else math.nan
            item[metric+"_sd"]=(sum((v-item[metric+"_mean"])**2 for v in vals)/(len(vals)-1))**0.5 if len(vals)>1 else math.nan
        summary.append(item)
    with (out/"highbw_summary_mean_sd.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    print(f"Saved {len(rows)} high-bandwidth replications to {out}")
    if missing: print(f"PARTIAL smoke dataset; {len(missing)} of 12 replications missing: {missing}")
    else: print("PASS: 4 configurations x 3 repetitions = 12 runs")
if __name__=="__main__": main()
)
CONF=re.compile(r"HighBW50_(ECDSA|MLDSA44|MLDSA65|Unsigned)")
UDP_ACTIVE_DURATION=290.0  # UDP BasicApp runs from 5s to 295s

def parse(path: Path):
    data=defaultdict(list)
    for line in path.read_text(errors="replace").splitlines():
        m=SCALAR.match(line.strip())
        if m:
            mod,quoted,bare,value=m.groups()
            data[(mod,quoted if quoted is not None else bare)].append(float(value))
    def get(module,metric):
        vals=data.get((module,metric),[])
        return vals[-1] if vals else math.nan
    def sum_suffix(suffix,metric):
        return sum(vals[-1] for (module,name),vals in data.items()
                   if module.endswith(suffix) and name==metric)
    ping="AODVNetwork.host[0].app[0]"
    src="AODVNetwork.host[1].app[0]"
    dst="AODVNetwork.host[49].app[0]"
    pings=get(ping,"Pings sent")
    ping_rx=get(ping,"pingRxSeq:count")
    rtt=get(ping,"rttMeanMs")
    udp_sent=get(src,"packetSent:count")
    udp_rx=get(dst,"packetReceived:count")
    udp_bytes=get(dst,"packetReceived:sum(packetBytes)")
    residual=[v[-1] for (m,n),v in data.items() if m.endswith(".energyStorage") and n=="residualEnergyCapacity:last"]
    energy=100.0-sum(residual)/len(residual) if residual else math.nan
    rq=sum_suffix(".aodv","routing.totalRreqSent")
    rp=sum_suffix(".aodv","routing.totalRrepSent")
    re_=sum_suffix(".aodv","routing.totalRerrSent")
    sc=sum_suffix(".aodv","pqc.totalSignCount")
    vc=sum_suffix(".aodv","pqc.totalVerifyCount")
    vf=sum_suffix(".aodv","pqc.totalVerifyFailures")
    st=sum_suffix(".aodv","pqc.totalSignTimeUs")
    vt=sum_suffix(".aodv","pqc.totalVerifyTimeUs")
    ce=sum_suffix(".aodv","pqc.totalCryptoEnergyJ")
    return {
      "ping_sent":pings,"ping_received":ping_rx,
      "ping_pdr_pct":100*ping_rx/pings if pings and not math.isnan(pings) else math.nan,
      "rtt_mean_ms":rtt,
      "udp_sent":udp_sent,"udp_received":udp_rx,
      "udp_pdr_pct":100*udp_rx/udp_sent if udp_sent and not math.isnan(udp_sent) else math.nan,
      "udp_received_bytes":udp_bytes,
      "udp_throughput_kbps":udp_bytes*8/UDP_ACTIVE_DURATION/1000 if not math.isnan(udp_bytes) else math.nan,
      "avg_energy_consumed_j_per_node":energy,"energy_nodes_sampled":len(residual),
      "routing_rreq_sent":rq,"routing_rrep_sent":rp,"routing_rerr_sent":re_,
      "routing_overhead_ratio_per_delivered_udp_packet":(rq+rp+re_)/udp_rx if udp_rx and not math.isnan(udp_rx) else math.nan,
      "pqc_sign_count":sc,"pqc_verify_count":vc,"pqc_verify_failures":vf,
      "pqc_total_sign_time_us":st,"pqc_total_verify_time_us":vt,
      "pqc_avg_sign_us":st/sc if sc else math.nan,
      "pqc_avg_verify_us":vt/vc if vc else math.nan,
      "pqc_total_crypto_energy_j":ce
    }

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",default="results/high_bandwidth_50mbps/raw")
    ap.add_argument("--output-dir",default="results/high_bandwidth_50mbps/analysis")
    ap.add_argument("--allow-partial",action="store_true",help="permit incomplete data for a smoke test")
    a=ap.parse_args()
    base=Path(a.input)
    files=sorted(base.glob("HighBW50_*/HighBW50_*.sca"))
    rows=[]
    for f in files:
        m=CONF.search(f.stem)
        if not m: continue
        key=m.group(1)
        algorithm={"MLDSA44":"ML-DSA-44","MLDSA65":"ML-DSA-65"}.get(key,key)
        rep=re.search(r"_rep(\d+)",f.stem)
        if not rep: continue
        metrics=parse(f)
        if metrics["energy_nodes_sampled"] != 50:
            raise SystemExit(f"{f}: expected 50 final energy samples, found {metrics['energy_nodes_sampled']}")
        if not math.isfinite(metrics["udp_pdr_pct"]) or not (0.0 <= metrics["udp_pdr_pct"] <= 100.0):
            raise SystemExit(f"{f}: invalid UDP PDR")
        if metrics["udp_received"] <= 0:
            raise SystemExit(f"{f}: no UDP packets received")
        if metrics["rtt_mean_ms"] is None or not math.isfinite(metrics["rtt_mean_ms"]):
            raise SystemExit(f"{f}: PingApp RTT statistic is missing")
        rows.append({"sca_file":str(f),"configuration":f"HighBW50_{key}",
                     "algorithm":algorithm,"rep":int(rep.group(1)),**metrics})
    expected={(k,r) for k in ("ECDSA","MLDSA44","MLDSA65","Unsigned") for r in (1,2,3)}
    observed={(x["configuration"].replace("HighBW50_",""),x["rep"]) for x in rows}
    missing=sorted(expected-observed)
    if not rows: raise SystemExit(f"No high-bandwidth .sca files under {base}")
    if missing and not a.allow_partial: raise SystemExit(f"Expected 12 runs; missing {missing}")
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    with (out/"highbw_per_repetition.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    metrics=[k for k in rows[0] if k not in ("sca_file","configuration","algorithm","rep")]
    summary=[]
    for algo in ("ECDSA","ML-DSA-44","ML-DSA-65","Unsigned"):
        group=[x for x in rows if x["algorithm"]==algo]
        if not group: continue
        item={"algorithm":algo,"n_repetitions":len(group)}
        for metric in metrics:
            vals=[float(x[metric]) for x in group if x[metric] is not None and math.isfinite(float(x[metric]))]
            item[metric+"_mean"]=sum(vals)/len(vals) if vals else math.nan
            item[metric+"_sd"]=(sum((v-item[metric+"_mean"])**2 for v in vals)/(len(vals)-1))**0.5 if len(vals)>1 else math.nan
        summary.append(item)
    with (out/"highbw_summary_mean_sd.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    print(f"Saved {len(rows)} high-bandwidth replications to {out}")
    if missing: print(f"PARTIAL smoke dataset; {len(missing)} of 12 replications missing: {missing}")
    else: print("PASS: 4 configurations x 3 repetitions = 12 runs")
if __name__=="__main__": main()
