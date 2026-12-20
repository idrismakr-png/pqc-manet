#!/usr/bin/env python3
"""Analyse the separate 50 Mbps multi-traffic AODV dataset.

UDP source/sink scalars provide PDR and payload throughput; PingApp provides
RTT. UDP throughput is normalised over the documented 290-second active
window (5–295 s), and routing overhead is normalised by UDP packets delivered.
"""
from __future__ import annotations
import argparse
import csv
import math
import re
from pathlib import Path
from collections import defaultdict

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
SCALAR = re.compile(
    rf'^scalar\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s+({NUMBER})\s*$'
)
STATISTIC = re.compile(
    r'^statistic\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s*$'
)
FIELD = re.compile(rf'^field\s+(\S+)\s+({NUMBER})\s*$')
CONFIG = re.compile(r"HighBW50_(ECDSA|MLDSA44|MLDSA65|Unsigned)")
UDP_ACTIVE_DURATION = 290.0


def parse(path: Path) -> dict:
    data = defaultdict(list)
    ping_rtt_means_ms = []
    current_statistic = None

    for raw in path.read_text(errors="replace").splitlines():
        line = raw.strip()
        stat = STATISTIC.match(line)
        if stat:
            module, quoted_name, bare_name = stat.groups()
            statistic_name = quoted_name if quoted_name is not None else bare_name
            current_statistic = (module, statistic_name)
            continue

        field = FIELD.match(line)
        if field and current_statistic is not None:
            field_name, field_value = field.groups()
            module, statistic_name = current_statistic
            if field_name == "mean" and statistic_name == "rtt" and module.endswith("app[0]"):
                ping_rtt_means_ms.append(float(field_value) * 1000.0)
            continue

        scalar = SCALAR.match(line)
        if scalar:
            current_statistic = None
            module, quoted_name, bare_name, value = scalar.groups()
            name = quoted_name if quoted_name is not None else bare_name
            data[(module, name)].append(float(value))

    def get(module: str, metric: str) -> float:
        values = data.get((module, metric), [])
        return values[-1] if values else math.nan

    def sum_suffix(suffix: str, metric: str) -> float:
        return sum(
            values[-1] for (module, name), values in data.items()
            if module.endswith(suffix) and name == metric
        )

    ping_module = "AODVNetwork.host[0].app[0]"
    udp_source = "AODVNetwork.host[1].app[0]"
    udp_sink = "AODVNetwork.host[49].app[0]"

    ping_sent = get(ping_module, "Pings sent")
    ping_received = get(ping_module, "pingRxSeq:count")
    legacy_rtt = get(ping_module, "rttMeanMs")
    if math.isfinite(legacy_rtt):
        rtt = legacy_rtt
    elif ping_rtt_means_ms:
        rtt = sum(ping_rtt_means_ms) / len(ping_rtt_means_ms)
    else:
        rtt = get(ping_module, "rtt:mean") * 1000.0

    udp_sent = get(udp_source, "packetSent:count")
    udp_received = get(udp_sink, "packetReceived:count")
    udp_received_bytes = get(udp_sink, "packetReceived:sum(packetBytes)")

    residual = [
        values[-1]
        for (module, metric), values in data.items()
        if module.endswith(".energyStorage") and metric == "residualEnergyCapacity:last"
    ]
    energy = 100.0 - sum(residual) / len(residual) if residual else math.nan

    rreq = sum_suffix(".aodv", "routing.totalRreqSent")
    rrep = sum_suffix(".aodv", "routing.totalRrepSent")
    rerr = sum_suffix(".aodv", "routing.totalRerrSent")
    sign_count = sum_suffix(".aodv", "pqc.totalSignCount")
    verify_count = sum_suffix(".aodv", "pqc.totalVerifyCount")
    verify_failures = sum_suffix(".aodv", "pqc.totalVerifyFailures")
    sign_us = sum_suffix(".aodv", "pqc.totalSignTimeUs")
    verify_us = sum_suffix(".aodv", "pqc.totalVerifyTimeUs")
    crypto_energy = sum_suffix(".aodv", "pqc.totalCryptoEnergyJ")

    return {
        "ping_sent": ping_sent,
        "ping_received": ping_received,
        "ping_pdr_pct": (
            100.0 * ping_received / ping_sent
            if ping_sent and not math.isnan(ping_sent) else math.nan
        ),
        "rtt_mean_ms": rtt,
        "udp_sent": udp_sent,
        "udp_received": udp_received,
        "udp_pdr_pct": (
            100.0 * udp_received / udp_sent
            if udp_sent and not math.isnan(udp_sent) else math.nan
        ),
        "udp_received_bytes": udp_received_bytes,
        "udp_throughput_kbps": (
            udp_received_bytes * 8.0 / UDP_ACTIVE_DURATION / 1000.0
            if not math.isnan(udp_received_bytes) else math.nan
        ),
        "avg_energy_consumed_j_per_node": energy,
        "energy_nodes_sampled": len(residual),
        "routing_rreq_sent": rreq,
        "routing_rrep_sent": rrep,
        "routing_rerr_sent": rerr,
        "routing_overhead_ratio_per_delivered_udp_packet": (
            (rreq + rrep + rerr) / udp_received
            if udp_received and not math.isnan(udp_received) else math.nan
        ),
        "pqc_sign_count": sign_count,
        "pqc_verify_count": verify_count,
        "pqc_verify_failures": verify_failures,
        "pqc_total_sign_time_us": sign_us,
        "pqc_total_verify_time_us": verify_us,
        "pqc_avg_sign_us": sign_us / sign_count if sign_count else math.nan,
        "pqc_avg_verify_us": verify_us / verify_count if verify_count else math.nan,
        "pqc_total_crypto_energy_j": crypto_energy,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="results/high_bandwidth_50mbps/raw")
    parser.add_argument("--output-dir", default="results/high_bandwidth_50mbps/analysis")
    parser.add_argument("--allow-partial", action="store_true",
                        help="permit incomplete datasets for a smoke test")
    args = parser.parse_args()

    base = Path(args.input)
    files = sorted(base.glob("HighBW50_*/HighBW50_*.sca"))
    if not files:
        raise SystemExit(f"No high-bandwidth .sca files found under {base}")

    rows = []
    for file in files:
        match = CONFIG.search(file.stem)
        if not match:
            continue
        key = match.group(1)
        algorithm = {"MLDSA44": "ML-DSA-44", "MLDSA65": "ML-DSA-65"}.get(key, key)
        repetition = re.search(r"_rep(\d+)", file.stem)
        if not repetition:
            continue

        metrics = parse(file)
        if metrics["energy_nodes_sampled"] != 50:
            raise SystemExit(
                f"{file}: expected 50 final energy samples, found {metrics['energy_nodes_sampled']}"
            )
        if not math.isfinite(metrics["udp_pdr_pct"]) or not (0.0 <= metrics["udp_pdr_pct"] <= 100.0):
            raise SystemExit(f"{file}: invalid UDP PDR")
        if metrics["udp_received"] <= 0:
            raise SystemExit(f"{file}: no UDP packets received")
        if not math.isfinite(metrics["rtt_mean_ms"]):
            raise SystemExit(f"{file}: PingApp RTT statistic is missing")

        rows.append({
            "sca_file": str(file),
            "configuration": f"HighBW50_{key}",
            "algorithm": algorithm,
            "rep": int(repetition.group(1)),
            **metrics,
        })

    expected = {
        (name, rep)
        for name in ("ECDSA", "MLDSA44", "MLDSA65", "Unsigned")
        for rep in (1, 2, 3)
    }
    observed = {
        (row["configuration"].replace("HighBW50_", ""), row["rep"])
        for row in rows
    }
    missing = sorted(expected - observed)
    if not args.allow_partial and missing:
        raise SystemExit(f"Expected 12 high-bandwidth runs; missing {missing}")
    if not rows:
        raise SystemExit(f"No parsable high-bandwidth outputs found under {base}")

    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)

    with (output / "highbw_per_repetition.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    metrics = [
        name for name in rows[0]
        if name not in ("sca_file", "configuration", "algorithm", "rep")
    ]
    summary = []
    for algorithm in ("ECDSA", "ML-DSA-44", "ML-DSA-65", "Unsigned"):
        group = [row for row in rows if row["algorithm"] == algorithm]
        if not group:
            continue
        item = {"algorithm": algorithm, "n_repetitions": len(group)}
        for metric in metrics:
            values = [
                float(row[metric]) for row in group
                if row[metric] is not None and math.isfinite(float(row[metric]))
            ]
            mean = sum(values) / len(values) if values else math.nan
            sd = (
                sum((value - mean) ** 2 for value in values) / (len(values) - 1)
            ) ** 0.5 if len(values) > 1 else math.nan
            item[metric + "_mean"] = mean
            item[metric + "_sd"] = sd
        summary.append(item)

    with (output / "highbw_summary_mean_sd.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0].keys()))
        writer.writeheader()
        writer.writerows(summary)

    print(f"Saved {len(rows)} high-bandwidth replications to {output}")
    if missing:
        print(f"PARTIAL smoke dataset: {len(missing)} of 12 runs are missing: {missing}")
    else:
        print("PASS: 4 configurations x 3 repetitions = 12 runs")


if __name__ == "__main__":
    main()
