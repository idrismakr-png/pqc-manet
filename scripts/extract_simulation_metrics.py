#!/usr/bin/env python3
"""Extract one metric row per OMNeT++ repetition from .sca output files."""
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
CONFIG_RE = re.compile(
    r'(?P<scenario>Scenario[ABC])_(?P<level>\d+)_(?P<crypto>ECDSA|Dilithium2|Dilithium3)'
)
UNSIGNED_RE = re.compile(r'Unsigned_(?P<scenario>Scenario[ABC])_(?P<level>\d+)')
HIGHBW_RE = re.compile(r'HighBW50_(?P<crypto>ECDSA|MLDSA44|MLDSA65|Unsigned)')


def parse_file(path: Path) -> dict[str, float]:
    scalar_values: dict[str, list[float]] = defaultdict(list)
    module_counts: dict[str, float] = defaultdict(float)
    residual_energy_j: list[float] = []
    rtt_stat_means_ms: list[float] = []
    current_statistic: tuple[str, str] | None = None

    for raw_line in path.read_text(errors="replace").splitlines():
        line = raw_line.strip()

        statistic_match = STATISTIC_RE.match(line)
        if statistic_match:
            module, quoted_name, bare_name = statistic_match.groups()
            statistic_name = quoted_name if quoted_name is not None else bare_name
            current_statistic = (module, statistic_name)
            continue

        field_match = FIELD_RE.match(line)
        if field_match and current_statistic is not None:
            field_name, field_value = field_match.groups()
            module, statistic_name = current_statistic
            if field_name == "mean" and statistic_name in ("rtt", "rtt:stats") and module.endswith("app[0]"):
                # INET 4.6 PingApp's native statistic stores seconds.
                rtt_stat_means_ms.append(float(field_value) * 1000.0)
            continue

        scalar_match = SCALAR_RE.match(line)
        if not scalar_match:
            continue

        current_statistic = None
        module, quoted_name, bare_name, raw_value = scalar_match.groups()
        metric_name = quoted_name if quoted_name is not None else bare_name
        value = float(raw_value)
        scalar_values[metric_name].append(value)

        if metric_name == "residualEnergyCapacity:last":
            residual_energy_j.append(value)
        if metric_name.startswith("routing.") or metric_name.startswith("pqc."):
            module_counts[metric_name] += value

    ping_module = "AODVNetwork.host[0].app[0]"
    pings_sent_values = scalar_values.get("Pings sent", [])
    pings_received_values = scalar_values.get("pingRxSeq:count", [])
    pings_sent = sum(pings_sent_values) if pings_sent_values else math.nan
    pings_received = sum(pings_received_values) if pings_received_values else math.nan

    # Prefer the historical convenience scalar; otherwise use INET's native statistic.
    rtt_scalars = scalar_values.get("rttMeanMs", [])
    if rtt_scalars:
        rtt_mean_ms = sum(rtt_scalars) / len(rtt_scalars)
    elif rtt_stat_means_ms:
        rtt_mean_ms = sum(rtt_stat_means_ms) / len(rtt_stat_means_ms)
    else:
        legacy_rtt_means_s = scalar_values.get("rtt:mean", [])
        rtt_mean_ms = (
            sum(legacy_rtt_means_s) / len(legacy_rtt_means_s) * 1000.0
            if legacy_rtt_means_s
            else math.nan
        )

    rreq_sent = module_counts.get("routing.totalRreqSent", 0.0)
    rrep_sent = module_counts.get("routing.totalRrepSent", 0.0)
    rerr_sent = module_counts.get("routing.totalRerrSent", 0.0)
    sign_count = module_counts.get("pqc.totalSignCount", 0.0)
    verify_count = module_counts.get("pqc.totalVerifyCount", 0.0)
    sign_time_us = module_counts.get("pqc.totalSignTimeUs", 0.0)
    verify_time_us = module_counts.get("pqc.totalVerifyTimeUs", 0.0)

    avg_energy_consumed = (
        100.0 - sum(residual_energy_j) / len(residual_energy_j)
        if residual_energy_j
        else math.nan
    )

    return {
        "pings_sent": pings_sent,
        "pings_received": pings_received,
        "PDR_pct": (
            pings_received / pings_sent * 100.0
            if pings_sent > 0 and math.isfinite(pings_received)
            else math.nan
        ),
        "rtt_mean_ms": rtt_mean_ms,
        "throughput_bps": (
            pings_received * 56.0 * 8.0 / 300.0
            if math.isfinite(pings_received)
            else math.nan
        ),
        "avg_energy_consumed": avg_energy_consumed,
        "routing_rreq_sent": rreq_sent,
        "routing_rrep_sent": rrep_sent,
        "routing_rerr_sent": rerr_sent,
        "routing_overhead_ratio": (
            (rreq_sent + rrep_sent + rerr_sent) / pings_received
            if pings_received > 0 and math.isfinite(pings_received)
            else math.nan
        ),
        "pqc_sign_count": sign_count,
        "pqc_verify_count": verify_count,
        "pqc_verify_failures": module_counts.get("pqc.totalVerifyFailures", 0.0),
        "pqc_total_sign_time_us": sign_time_us,
        "pqc_total_verify_time_us": verify_time_us,
        "pqc_avg_sign_us": sign_time_us / sign_count if sign_count > 0 else math.nan,
        "pqc_avg_verify_us": verify_time_us / verify_count if verify_count > 0 else math.nan,
        "pqc_total_crypto_energy_j": module_counts.get("pqc.totalCryptoEnergyJ", math.nan),
        "node_count_energy_samples": float(len(residual_energy_j)),
    }


def metadata(path: Path) -> dict[str, str]:
    """Return scenario, level and algorithm labels from a config-based filename."""
    stem_or_folder = path.stem if path.stem else path.parent.name
    match = CONFIG_RE.search(stem_or_folder) or CONFIG_RE.search(path.parent.name)
    if match:
        result = match.groupdict()
        result["crypto"] = {
            "Dilithium2": "ML-DSA-44",
            "Dilithium3": "ML-DSA-65",
        }.get(result["crypto"], result["crypto"])
        return result

    match = UNSIGNED_RE.search(stem_or_folder) or UNSIGNED_RE.search(path.parent.name)
    if match:
        result = match.groupdict()
        result["crypto"] = "Unsigned"
        return result

    match = HIGHBW_RE.search(stem_or_folder) or HIGHBW_RE.search(path.parent.name)
    if match:
        return {
            "scenario": "HighBW50",
            "level": "50Mbps@10mps",
            "crypto": {
                "MLDSA44": "ML-DSA-44",
                "MLDSA65": "ML-DSA-65",
            }.get(match.group("crypto"), match.group("crypto")),
        }

    return {"scenario": "Unknown", "level": "", "crypto": "Unknown"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="results/main_authenticated/raw")
    parser.add_argument("--output", default="results/analysis/main_per_repetition.csv")
    parser.add_argument("--expected-runs", type=int, default=None)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()

    files = sorted(Path(args.input).rglob("*.sca"))
    if not files:
        raise SystemExit(f"No .sca files found under {args.input}")
    if args.expected_runs is not None and len(files) != args.expected_runs and not args.allow_partial:
        raise SystemExit(
            f"Expected {args.expected_runs} scalar files under {args.input}; found {len(files)}"
        )

    rows: list[dict[str, object]] = []
    for path in files:
        meta = metadata(path)
        metrics = parse_file(path)
        if meta["scenario"] == "Unknown":
            raise SystemExit(f"{path}: cannot identify scenario/configuration")
        if not math.isfinite(metrics["pings_sent"]) or metrics["pings_sent"] <= 0:
            raise SystemExit(f"{path}: missing/invalid PingApp 'Pings sent' scalar")
        if not math.isfinite(metrics["pings_received"]):
            raise SystemExit(f"{path}: missing PingApp pingRxSeq:count scalar")

        expected_nodes = int(meta["level"]) if meta["scenario"] == "ScenarioA" else 50
        if (
            metrics["node_count_energy_samples"] != expected_nodes
            or not math.isfinite(metrics["avg_energy_consumed"])
        ):
            raise SystemExit(
                f"{path}: expected {expected_nodes} final energy samples, "
                f"found {metrics['node_count_energy_samples']}"
            )
        if metrics["avg_energy_consumed"] <= 0:
            raise SystemExit(
                f"{path}: no radio/crypto energy consumed; check the radio energySourceModule binding"
            )
        if not 0.0 <= metrics["PDR_pct"] <= 100.0:
            raise SystemExit(f"{path}: implausible PDR {metrics['PDR_pct']}")

        if meta["crypto"] in ("ECDSA", "ML-DSA-44", "ML-DSA-65"):
            for field_name in (
                "pqc_sign_count",
                "pqc_verify_count",
                "pqc_total_sign_time_us",
                "pqc_total_verify_time_us",
                "pqc_total_crypto_energy_j",
            ):
                if not math.isfinite(metrics[field_name]):
                    raise SystemExit(f"{path}: authenticated run is missing {field_name}")
            if metrics["pqc_sign_count"] <= 0:
                raise SystemExit(f"{path}: authenticated run has no signing operations")
            if metrics["pqc_avg_sign_us"] <= 0:
                raise SystemExit(f"{path}: invalid mean signing time")
            # Sparse seeds can legitimately receive no AODV control packet to verify.
            # Keep that verification mean undefined instead of rejecting the run.
            if metrics["pqc_verify_count"] > 0 and metrics["pqc_avg_verify_us"] <= 0:
                raise SystemExit(f"{path}: invalid mean verification time")

        if metrics["pings_received"] > 0 and not math.isfinite(metrics["rtt_mean_ms"]):
            raise SystemExit(f"{path}: PingApp received replies but RTT statistics are missing")

        repetition_match = re.search(r"_rep(\d+)", path.stem)
        rows.append(
            {
                "sca_file": str(path),
                **meta,
                "config": path.parent.name,
                "rep": int(repetition_match.group(1)) if repetition_match else "",
                **metrics,
            }
        )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Extracted {len(rows)} .sca files -> {output_path}")


if __name__ == "__main__":
    main()
