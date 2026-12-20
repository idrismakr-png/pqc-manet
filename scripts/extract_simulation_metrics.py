#!/usr/bin/env python3
"""Extract one row per OMNeT++ repetition from .sca files.

Supports both the historical thesis scalar name (rttMeanMs) and the native
INET 4.6 PingApp statistic block (statistic ... rtt / field mean ...).
Missing values are never silently replaced with zero.
"""
from __future__ import annotations
import argparse
import csv
import math
import re
from pathlib import Path
from collections import defaultdict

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


def parse_file(path: Path) -> dict:
    scalars = defaultdict(list)
    residual = []
    module_counts = defaultdict(float)
    rtt_statistic_means_ms = []
    active_statistic = None

    for raw in path.read_text(errors="replace").splitlines():
        line = raw.strip()

        stat = STATISTIC_RE.match(line)
        if stat:
            module, quoted_name, bare_name = stat.groups()
            statistic_name = quoted_name if quoted_name is not None else bare_name
            active_statistic = (module, statistic_name)
            continue

        field = FIELD_RE.match(line)
        if field and active_statistic is not None:
            field_name, field_value = field.groups()
            module, statistic_name = active_statistic
            if field_name == "mean" and statistic_name == "rtt" and module.endswith("app[0]"):
                # INET 4.6 PingApp RTT values are SimTime seconds.
                rtt_statistic_means_ms.append(float(field_value) * 1000.0)
            continue

        scalar = SCALAR_RE.match(line)
        if not scalar:
            continue
        active_statistic = None
        module, quoted_name, bare_name, value = scalar.groups()
        name = quoted_name if quoted_name is not None else bare_name
        number = float(value)

        scalars[name].append(number)
        if name == "residualEnergyCapacity:last":
            residual.append(number)
        if name.startswith("routing.") or name.startswith("pqc."):
            module_counts[name] += number

    sent_values = scalars.get("Pings sent", [])
    received_values = scalars.get("pingRxSeq:count", [])
    sent = sum(sent_values) if sent_values else math.nan
    received = sum(received_values) if received_values else math.nan

    # Preserve the old manuscript scalar when present; otherwise use INET 4.6.
    if scalars.get("rttMeanMs"):
        rtt = sum(scalars["rttMeanMs"]) / len(scalars["rttMeanMs"])
    elif rtt_statistic_means_ms:
        rtt = sum(rtt_statistic_means_ms) / len(rtt_statistic_means_ms)
    elif scalars.get("rtt:mean"):
        rtt = (sum(scalars["rtt:mean"]) / len(scalars["rtt:mean"])) * 1000.0
    else:
        rtt = math.nan

    energy = 100.0 - (sum(residual) / len(residual)) if residual else math.nan
    rreq = module_counts.get("routing.totalRreqSent", 0.0)
    rrep = module_counts.get("routing.totalRrepSent", 0.0)
    rerr = module_counts.get("routing.totalRerrSent", 0.0)
    sign_count = module_counts.get("pqc.totalSignCount", 0.0)
    verify_count = module_counts.get("pqc.totalVerifyCount", 0.0)
    sign_us = module_counts.get("pqc.totalSignTimeUs", 0.0)
    verify_us = module_counts.get("pqc.totalVerifyTimeUs", 0.0)

    return {
        "pings_sent": sent,
        "pings_received": received,
        "PDR_pct": (received / sent * 100.0) if sent and not math.isnan(sent) else math.nan,
        "rtt_mean_ms": rtt,
        "throughput_bps": (received * 56.0 * 8.0 / 300.0) if not math.isnan(received) else math.nan,
        "avg_energy_consumed": energy,
        "routing_rreq_sent": rreq,
        "routing_rrep_sent": rrep,
        "routing_rerr_sent": rerr,
        "routing_overhead_ratio": ((rreq + rrep + rerr) / received)
            if received and not math.isnan(received) else math.nan,
        "pqc_sign_count": sign_count,
        "pqc_verify_count": verify_count,
        "pqc_verify_failures": module_counts.get("pqc.totalVerifyFailures", 0.0),
        "pqc_total_sign_time_us": sign_us,
        "pqc_total_verify_time_us": verify_us,
        "pqc_avg_sign_us": (sign_us / sign_count) if sign_count else math.nan,
        "pqc_avg_verify_us": (verify_us / verify_count) if verify_count else math.nan,
        "pqc_total_crypto_energy_j": module_counts.get("pqc.totalCryptoEnergyJ", math.nan),
        "node_count_energy_samples": len(residual),
    }


def metadata(path: Path) -> dict:
    stem = path.stem
    match = CONFIG_RE.search(stem)
    if match:
        data = match.groupdict()
        data["crypto"] = {
            "Dilithium2": "ML-DSA-44",
            "Dilithium3": "ML-DSA-65",
        }.get(data["crypto"], data["crypto"])
        return data

    match = UNSIGNED_RE.search(stem) or UNSIGNED_RE.search(path.parent.name)
    if match:
        data = match.groupdict()
        data["crypto"] = "Unsigned"
        return data

    match = HIGHBW_RE.search(stem) or HIGHBW_RE.search(path.parent.name)
    if match:
        name = match.group("crypto")
        return {
            "scenario": "HighBW50",
            "level": "50Mbps@10mps",
            "crypto": {"MLDSA44": "ML-DSA-44", "MLDSA65": "ML-DSA-65"}.get(name, name),
        }

    return {"scenario": "Unknown", "level": "", "crypto": "Unknown"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="results/main_authenticated/raw")
    parser.add_argument("--output", default="results/analysis/main_per_repetition.csv")
    parser.add_argument("--expected-runs", type=int, default=None)
    parser.add_argument("--allow-partial", action="store_true",
                        help="allow a smoke-test subset while validating each file")
    args = parser.parse_args()

    files = sorted(Path(args.input).rglob("*.sca"))
    if not files:
        raise SystemExit(f"No .sca files found under {args.input}")
    if args.expected_runs is not None and len(files) != args.expected_runs and not args.allow_partial:
        raise SystemExit(
            f"Expected {args.expected_runs} scalar files under {args.input}; found {len(files)}"
        )

    rows = []
    for file in files:
        meta = metadata(file)
        metrics = parse_file(file)

        if meta["scenario"] == "Unknown":
            raise SystemExit(f"{file}: cannot identify scenario/configuration")
        if not math.isfinite(metrics["pings_sent"]) or metrics["pings_sent"] <= 0:
            raise SystemExit(f'{file}: missing/invalid PingApp "Pings sent" scalar')
        if not math.isfinite(metrics["pings_received"]):
            raise SystemExit(f"{file}: missing PingApp pingRxSeq:count scalar")
        expected_nodes = int(meta["level"]) if meta["scenario"] == "ScenarioA" else 50
        if (
            metrics["node_count_energy_samples"] != expected_nodes
            or not math.isfinite(metrics["avg_energy_consumed"])
        ):
            raise SystemExit(
                f"{file}: expected {expected_nodes} final energy samples, "
                f"found {metrics['node_count_energy_samples']}"
            )
        if not (0.0 <= metrics["PDR_pct"] <= 100.0):
            raise SystemExit(f'{file}: implausible PDR {metrics["PDR_pct"]}')
        if metrics["pings_received"] > 0 and not math.isfinite(metrics["rtt_mean_ms"]):
            raise SystemExit(
                f"{file}: PingApp received replies but neither rttMeanMs nor INET rtt mean exists"
            )

        if meta["crypto"] in ("ECDSA", "ML-DSA-44", "ML-DSA-65"):
            for field_name in (
                "pqc_sign_count",
                "pqc_verify_count",
                "pqc_total_sign_time_us",
                "pqc_total_verify_time_us",
                "pqc_total_crypto_energy_j",
            ):
                if not math.isfinite(metrics[field_name]):
                    raise SystemExit(f"{file}: authenticated run is missing {field_name}")
            if metrics["pqc_sign_count"] <= 0 or metrics["pqc_verify_count"] <= 0:
                raise SystemExit(f"{file}: authenticated run has no sign/verify operations")
            if metrics["pqc_avg_sign_us"] <= 0 or metrics["pqc_avg_verify_us"] <= 0:
                raise SystemExit(f"{file}: invalid mean sign/verify timing")

        repetition = re.search(r"_rep(\d+)", file.stem)
        rows.append({
            "sca_file": str(file),
            **meta,
            "config": file.parent.name,
            "rep": int(repetition.group(1)) if repetition else "",
            **metrics,
        })

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Extracted {len(rows)} .sca files -> {output}")


if __name__ == "__main__":
    main()
