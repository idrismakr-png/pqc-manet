#!/usr/bin/env python3
"""Analyse supplementary 50 Mbps AODV runs; keep UDP and PingApp metrics separate."""
from __future__ import annotations

import argparse
import csv
import math
import re
from collections import defaultdict
from pathlib import Path

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
SCALAR_RE = re.compile(
    rf'^scalar\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s+({NUMBER})\s*$'
)
STATISTIC_RE = re.compile(
    r'^statistic\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s*$'
)
FIELD_RE = re.compile(rf'^field\s+(\S+)\s+({NUMBER})\s*$')
CONFIG_RE = re.compile(r"HighBW50_(ECDSA|MLDSA44|MLDSA65|Unsigned)")
UDP_ACTIVE_DURATION_S = 290.0  # UDP BasicApp runs from 5 s to 295 s.
SIMULATION_DURATION_S = 300.0


def parse_sca(path: Path) -> dict[str, float]:
    """Parse one .sca file, including INET's statistic/field RTT format."""
    data: dict[tuple[str, str], list[float]] = defaultdict(list)
    rtt_stat_means_ms: list[float] = []
    current_statistic: tuple[str, str] | None = None

    for raw_line in path.read_text(errors="replace").splitlines():
        line = raw_line.strip()

        stat_match = STATISTIC_RE.match(line)
        if stat_match:
            module, quoted_name, bare_name = stat_match.groups()
            current_statistic = (
                module,
                quoted_name if quoted_name is not None else bare_name,
            )
            continue

        field_match = FIELD_RE.match(line)
        if field_match and current_statistic is not None:
            field_name, field_value = field_match.groups()
            module, statistic_name = current_statistic
            if field_name == "mean" and statistic_name in ("rtt", "rtt:stats") and module.endswith("app[0]"):
                # INET records PingApp RTT in seconds inside the statistic block.
                rtt_stat_means_ms.append(float(field_value) * 1000.0)
            continue

        scalar_match = SCALAR_RE.match(line)
        if scalar_match:
            current_statistic = None
            module, quoted_name, bare_name, raw_value = scalar_match.groups()
            metric_name = quoted_name if quoted_name is not None else bare_name
            data[(module, metric_name)].append(float(raw_value))

    def get(module: str, metric: str) -> float:
        values = data.get((module, metric), [])
        return values[-1] if values else math.nan

    def sum_suffix(suffix: str, metric: str) -> float:
        return sum(
            values[-1]
            for (module, name), values in data.items()
            if module.endswith(suffix) and name == metric
        )

    ping_module = "AODVNetwork.host[0].app[0]"
    udp_source_module = "AODVNetwork.host[1].app[0]"
    udp_sink_module = "AODVNetwork.host[49].app[0]"

    ping_sent = get(ping_module, "Pings sent")
    ping_received = get(ping_module, "pingRxSeq:count")
    rtt_scalar_ms = get(ping_module, "rttMeanMs")
    if math.isfinite(rtt_scalar_ms):
        rtt_mean_ms = rtt_scalar_ms
    elif rtt_stat_means_ms:
        rtt_mean_ms = sum(rtt_stat_means_ms) / len(rtt_stat_means_ms)
    else:
        rtt_legacy_mean_s = get(ping_module, "rtt:mean")
        rtt_mean_ms = (
            rtt_legacy_mean_s * 1000.0
            if math.isfinite(rtt_legacy_mean_s)
            else math.nan
        )

    udp_sent = get(udp_source_module, "packetSent:count")
    udp_received = get(udp_sink_module, "packetReceived:count")
    udp_received_bytes = get(udp_sink_module, "packetReceived:sum(packetBytes)")

    residual_energy_j = [
        values[-1]
        for (module, metric), values in data.items()
        if module.endswith(".energyStorage") and metric == "residualEnergyCapacity:last"
    ]
    energy_consumed_j_per_node = (
        100.0 - sum(residual_energy_j) / len(residual_energy_j)
        if residual_energy_j
        else math.nan
    )

    rreq_sent = sum_suffix(".aodv", "routing.totalRreqSent")
    rrep_sent = sum_suffix(".aodv", "routing.totalRrepSent")
    rerr_sent = sum_suffix(".aodv", "routing.totalRerrSent")
    sign_count = sum_suffix(".aodv", "pqc.totalSignCount")
    verify_count = sum_suffix(".aodv", "pqc.totalVerifyCount")
    verify_failures = sum_suffix(".aodv", "pqc.totalVerifyFailures")
    sign_time_us = sum_suffix(".aodv", "pqc.totalSignTimeUs")
    verify_time_us = sum_suffix(".aodv", "pqc.totalVerifyTimeUs")
    crypto_energy_j = sum_suffix(".aodv", "pqc.totalCryptoEnergyJ")

    return {
        "ping_sent": ping_sent,
        "ping_received": ping_received,
        "ping_pdr_pct": (
            100.0 * ping_received / ping_sent
            if ping_sent > 0 and math.isfinite(ping_sent) and math.isfinite(ping_received)
            else math.nan
        ),
        "rtt_mean_ms": rtt_mean_ms,
        "udp_sent": udp_sent,
        "udp_received": udp_received,
        "udp_pdr_pct": (
            100.0 * udp_received / udp_sent
            if udp_sent > 0 and math.isfinite(udp_sent) and math.isfinite(udp_received)
            else math.nan
        ),
        "udp_received_bytes": udp_received_bytes,
        "udp_throughput_kbps": (
            udp_received_bytes * 8.0 / UDP_ACTIVE_DURATION_S / 1000.0
            if math.isfinite(udp_received_bytes)
            else math.nan
        ),
        "avg_energy_consumed_j_per_node": energy_consumed_j_per_node,
        "energy_nodes_sampled": float(len(residual_energy_j)),
        "routing_rreq_sent": rreq_sent,
        "routing_rrep_sent": rrep_sent,
        "routing_rerr_sent": rerr_sent,
        "routing_overhead_ratio_per_delivered_udp_packet": (
            (rreq_sent + rrep_sent + rerr_sent) / udp_received
            if udp_received > 0 and math.isfinite(udp_received)
            else math.nan
        ),
        "pqc_sign_count": sign_count,
        "pqc_verify_count": verify_count,
        "pqc_verify_failures": verify_failures,
        "pqc_total_sign_time_us": sign_time_us,
        "pqc_total_verify_time_us": verify_time_us,
        "pqc_avg_sign_us": sign_time_us / sign_count if sign_count > 0 else math.nan,
        "pqc_avg_verify_us": verify_time_us / verify_count if verify_count > 0 else math.nan,
        "pqc_total_crypto_energy_j": crypto_energy_j,
    }


def parse(path: Path) -> dict[str, float]:
    """Compatibility alias used by the parser regression tests."""
    return parse_sca(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="results/high_bandwidth_50mbps/raw")
    parser.add_argument("--output-dir", default="results/high_bandwidth_50mbps/analysis")
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="permit an incomplete data set for a smoke test",
    )
    args = parser.parse_args()

    input_root = Path(args.input)
    files = sorted(input_root.glob("HighBW50_*/HighBW50_*.sca"))
    rows: list[dict[str, object]] = []

    for path in files:
        config_match = CONFIG_RE.search(path.stem)
        repetition_match = re.search(r"_rep(\d+)", path.stem)
        if not config_match or not repetition_match:
            continue

        short_name = config_match.group(1)
        algorithm = {
            "MLDSA44": "ML-DSA-44",
            "MLDSA65": "ML-DSA-65",
        }.get(short_name, short_name)
        metrics = parse_sca(path)

        if metrics["energy_nodes_sampled"] != 50:
            raise SystemExit(
                f"{path}: expected 50 final energy samples, "
                f"found {metrics['energy_nodes_sampled']}"
            )
        if not math.isfinite(metrics["udp_pdr_pct"]) or not 0.0 <= metrics["udp_pdr_pct"] <= 100.0:
            raise SystemExit(f"{path}: invalid UDP PDR")
        if metrics["udp_sent"] != 2320:
            raise SystemExit(
                f"{path}: expected 2,320 UDP packets sent in the 5-295 s window, "
                f"found {metrics['udp_sent']}"
            )
        if metrics["udp_received"] <= 0:
            raise SystemExit(f"{path}: no UDP packets received")
        if metrics["udp_received_bytes"] != metrics["udp_received"] * 512:
            raise SystemExit(f"{path}: UDP received bytes do not match 512-byte payload accounting")
        if (
            not math.isfinite(metrics["avg_energy_consumed_j_per_node"])
            or metrics["avg_energy_consumed_j_per_node"] <= 0
        ):
            raise SystemExit(
                f"{path}: radio/crypto energy is not being consumed; "
                "check radio energySourceModule binding"
            )
        if not math.isfinite(metrics["rtt_mean_ms"]):
            raise SystemExit(f"{path}: PingApp RTT statistic is missing")
        if algorithm != "Unsigned":
            if metrics["pqc_sign_count"] <= 0 or metrics["pqc_verify_count"] <= 0:
                raise SystemExit(f"{path}: signed algorithm has no signing/verification operations")
        elif metrics["pqc_sign_count"] != 0 or metrics["pqc_verify_count"] != 0:
            raise SystemExit(f"{path}: unsigned algorithm unexpectedly performed crypto operations")

        rows.append(
            {
                "sca_file": str(path),
                "configuration": f"HighBW50_{short_name}",
                "algorithm": algorithm,
                "rep": int(repetition_match.group(1)),
                **metrics,
            }
        )

    expected = {
        (algorithm, rep)
        for algorithm in ("ECDSA", "MLDSA44", "MLDSA65", "Unsigned")
        for rep in (1, 2, 3)
    }
    observed_keys = [
        (str(row["configuration"]).replace("HighBW50_", ""), int(row["rep"]))
        for row in rows
    ]
    if len(observed_keys) != len(set(observed_keys)):
        duplicates = sorted({
            key for key in observed_keys if observed_keys.count(key) > 1
        })
        raise SystemExit(f"Duplicate high-bandwidth configuration/repetition outputs: {duplicates}")
    observed = set(observed_keys)
    missing = sorted(expected - observed)
    unexpected = sorted(observed - expected)
    if unexpected:
        raise SystemExit(f"Unexpected high-bandwidth configuration/repetition outputs: {unexpected}")
    if not args.allow_partial and len(rows) != len(expected):
        raise SystemExit(
            f"Expected exactly {len(expected)} unique high-bandwidth runs; found {len(rows)}"
        )
    if not rows:
        raise SystemExit(f"No high-bandwidth .sca files found under {input_root}")
    if missing and not args.allow_partial:
        raise SystemExit(f"Expected 12 high-bandwidth runs; missing {missing}")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    per_rep_path = output_dir / "highbw_per_repetition.csv"
    with per_rep_path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    metric_names = [
        name for name in rows[0]
        if name not in ("sca_file", "configuration", "algorithm", "rep")
    ]
    summaries: list[dict[str, object]] = []
    for algorithm in ("ECDSA", "ML-DSA-44", "ML-DSA-65", "Unsigned"):
        group = [row for row in rows if row["algorithm"] == algorithm]
        if not group:
            continue
        summary: dict[str, object] = {
            "algorithm": algorithm,
            "n_repetitions": len(group),
        }
        for metric in metric_names:
            values = [
                float(row[metric])
                for row in group
                if row[metric] is not None and math.isfinite(float(row[metric]))
            ]
            mean = sum(values) / len(values) if values else math.nan
            sd = (
                math.sqrt(sum((value - mean) ** 2 for value in values) / (len(values) - 1))
                if len(values) > 1
                else math.nan
            )
            summary[f"{metric}_mean"] = mean
            summary[f"{metric}_sd"] = sd
        summaries.append(summary)

    summary_path = output_dir / "highbw_summary_mean_sd.csv"
    with summary_path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(summaries[0].keys()))
        writer.writeheader()
        writer.writerows(summaries)

    print(f"Saved {len(rows)} high-bandwidth replications to {output_dir}")
    if missing:
        print(f"PARTIAL smoke dataset; {len(missing)} of 12 replications missing: {missing}")
    else:
        print("PASS: 4 configurations x 3 repetitions = 12 runs")


if __name__ == "__main__":
    main()
