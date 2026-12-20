#!/usr/bin/env python3
"""Regenerate Appendix C.3 tables and figures from the fresh 390-run dataset.

Plot definitions, labels, colours, markers and figure filenames follow the
dissertation's Appendix C.3 regenerate_all.py.  Inputs are the canonical
fresh-analysis CSVs produced by aggregate_main.py; no archived reference
results are used here.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

CRYPTOS = ["ECDSA", "ML-DSA-44", "ML-DSA-65"]
COLORS = {
    "ECDSA": "#1f77b4",
    "ML-DSA-44": "#2ca02c",
    "ML-DSA-65": "#d62728",
}
MARKERS = {"ECDSA": "o", "ML-DSA-44": "s", "ML-DSA-65": "^"}
METRICS = [
    "PDR_pct",
    "rtt_mean_ms",
    "throughput_bps",
    "avg_energy_consumed",
    "routing_overhead_ratio",
    "pqc_avg_sign_us",
    "pqc_avg_verify_us",
]


def load_inputs(input_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    per = pd.read_csv(input_dir / "per_configuration_summary.csv")
    overall = pd.read_csv(input_dir / "overall_algorithm_summary.csv")
    tests = pd.read_csv(input_dir / "paired_t_tests.csv")

    required_per = {
        "config", "scenario", "level", "crypto", "n",
        *[f"{metric}_{suffix}" for metric in METRICS for suffix in ("mean", "sd", "lo", "hi")],
    }
    required_overall = {
        "crypto", "n_configs",
        *[f"{metric}_{suffix}" for metric in METRICS for suffix in ("mean", "sd", "lo", "hi")],
    }
    missing_per = sorted(required_per - set(per.columns))
    missing_overall = sorted(required_overall - set(overall.columns))
    if missing_per:
        raise SystemExit(f"Per-configuration summary is missing columns: {missing_per}")
    if missing_overall:
        raise SystemExit(f"Overall summary is missing columns: {missing_overall}")

    if len(per) != 39 or per["config"].nunique() != 39:
        raise SystemExit(
            f"Appendix C.3 figures require 39 authenticated configurations; found "
            f"{len(per)} rows and {per['config'].nunique()} unique configurations"
        )
    if set(per["crypto"].dropna().unique()) != set(CRYPTOS):
        raise SystemExit("Appendix C.3 requires ECDSA, ML-DSA-44 and ML-DSA-65")
    for algorithm in CRYPTOS:
        subset = per[per["crypto"] == algorithm]
        if len(subset) != 13 or subset["config"].nunique() != 13:
            raise SystemExit(f"{algorithm}: expected 13 matched configurations; found {len(subset)}")
        if set(overall.loc[overall["crypto"] == algorithm, "n_configs"].astype(int)) != {13}:
            raise SystemExit(f"{algorithm}: overall summary must be based on 13 configurations")

    expected_scenarios = {
        "ScenarioA": {"25", "50", "75", "100"},
        "ScenarioB": {"0", "5", "10", "15", "20"},
        "ScenarioC": {"1", "2", "4", "8"},
    }
    for scenario, levels in expected_scenarios.items():
        subset = per[per["scenario"] == scenario]
        actual = set(subset["level"].astype(str).str.lstrip("0").replace("", "0"))
        if actual != levels:
            raise SystemExit(
                f"{scenario}: expected levels {sorted(levels)}, found {sorted(actual)}"
            )
        if subset["config"].nunique() != len(levels) * 3:
            raise SystemExit(f"{scenario}: unexpected number of algorithm/configuration rows")

    for metric in METRICS:
        if not np.isfinite(per[f"{metric}_mean"].to_numpy(float)).all():
            raise SystemExit(f"Per-configuration {metric} contains non-finite means")
    return per, overall, tests


def export_appendix_tables(
    per: pd.DataFrame,
    overall: pd.DataFrame,
    tests: pd.DataFrame,
    output_dir: Path,
) -> None:
    """Write the Appendix C.3 table filenames alongside canonical CSV outputs."""
    per.sort_values(["scenario", "level", "crypto"]).to_csv(
        output_dir / "summary_means_ci.csv", index=False
    )
    for scenario in ("ScenarioA", "ScenarioB", "ScenarioC"):
        subset = per[per["scenario"] == scenario].copy()
        subset = subset.sort_values(["level", "crypto"])
        subset.to_csv(output_dir / f"table_{scenario}.csv", index=False)
    overall.set_index("crypto").loc[CRYPTOS].reset_index().to_csv(
        output_dir / "table_overall.csv", index=False
    )

    expected_test_cols = {
        "comparison", "metric", "n_pairs", "mean_left", "mean_right",
        "mean_difference_left_minus_right", "t_stat", "p_value", "significant_p05",
    }
    missing = sorted(expected_test_cols - set(tests.columns))
    if missing:
        raise SystemExit(f"Paired t-test summary is missing columns: {missing}")
    appendix_tests = tests.rename(
        columns={
            "mean_left": "mean_A",
            "mean_right": "mean_B",
            "mean_difference_left_minus_right": "mean_diff",
        }
    )
    appendix_tests[
        ["comparison", "metric", "n_pairs", "mean_A", "mean_B", "mean_diff",
         "t_stat", "p_value", "significant_p05"]
    ].to_csv(output_dir / "table_ttests.csv", index=False)


def plot_metric_vs_level(
    per: pd.DataFrame,
    output_dir: Path,
    scenario: str,
    x_values: list[int],
    x_label: str,
    metric: str,
    y_label: str,
    filename: str,
    title: str,
) -> None:
    subset = per[per["scenario"] == scenario].copy()
    subset["x"] = pd.to_numeric(subset["level"], errors="raise").astype(int)
    if sorted(subset["x"].unique().tolist()) != sorted(x_values):
        raise SystemExit(
            f"{scenario}: {filename} expected x values {x_values}, "
            f"found {sorted(subset['x'].unique().tolist())}"
        )

    fig, ax = plt.subplots(figsize=(8, 5))
    for algorithm in CRYPTOS:
        group = subset[subset["crypto"] == algorithm].sort_values("x")
        y = group[f"{metric}_mean"].to_numpy(float)
        low = group[f"{metric}_lo"].to_numpy(float)
        high = group[f"{metric}_hi"].to_numpy(float)
        y_error = np.vstack([y - low, high - y])
        ax.errorbar(
            group["x"].to_numpy(float),
            y,
            yerr=y_error,
            marker=MARKERS[algorithm],
            color=COLORS[algorithm],
            label=algorithm,
            linewidth=2,
            markersize=8,
            capsize=5,
        )
    ax.set_xlabel(x_label, fontsize=12)
    ax.set_ylabel(y_label, fontsize=12)
    ax.set_title(title, fontsize=13)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=10)
    fig.tight_layout()
    fig.savefig(output_dir / filename, dpi=200)
    plt.close(fig)
    print(f"Wrote {filename}")


def one_overall_row(overall: pd.DataFrame, algorithm: str) -> pd.Series:
    rows = overall[overall["crypto"] == algorithm]
    if len(rows) != 1:
        raise SystemExit(f"Expected exactly one overall summary row for {algorithm}; found {len(rows)}")
    return rows.iloc[0]


def generate_figures(per: pd.DataFrame, overall: pd.DataFrame, output_dir: Path) -> None:
    # Figures 1-7: the seven Appendix C.3 line plots with 95% CIs.
    plot_specs = [
        ("ScenarioA", [25, 50, 75, 100], "Number of nodes",
         "PDR_pct", "PDR (%)", "fig1_pdr_vs_density.png", "PDR vs Node Density"),
        ("ScenarioB", [0, 5, 10, 15, 20], "Mobility speed (m/s)",
         "PDR_pct", "PDR (%)", "fig2_pdr_vs_mobility.png", "PDR vs Mobility Speed"),
        ("ScenarioC", [1, 2, 4, 8], "Traffic load (pkt/s)",
         "PDR_pct", "PDR (%)", "fig3_pdr_vs_traffic.png", "PDR vs Traffic Load"),
        ("ScenarioA", [25, 50, 75, 100], "Number of nodes",
         "rtt_mean_ms", "E2E delay (ms)", "fig4_delay_vs_density.png", "E2E Delay vs Node Density"),
        ("ScenarioA", [25, 50, 75, 100], "Number of nodes",
         "avg_energy_consumed", "Energy (J)", "fig5_energy_vs_density.png", "Energy vs Node Density"),
        ("ScenarioA", [25, 50, 75, 100], "Number of nodes",
         "throughput_bps", "Throughput (bps)", "fig6_throughput_vs_density.png", "Throughput vs Node Density"),
        ("ScenarioA", [25, 50, 75, 100], "Number of nodes",
         "routing_overhead_ratio", "Routing overhead", "fig7_routing_overhead_vs_density.png",
         "Routing Overhead vs Node Density"),
    ]
    for spec in plot_specs:
        plot_metric_vs_level(per, output_dir, *spec)

    # Figure 8: mean signing and verification time by algorithm.
    x = np.arange(len(CRYPTOS))
    width = 0.35
    signing_means = [float(one_overall_row(overall, alg)["pqc_avg_sign_us_mean"]) for alg in CRYPTOS]
    verification_means = [float(one_overall_row(overall, alg)["pqc_avg_verify_us_mean"]) for alg in CRYPTOS]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(x - width / 2, signing_means, width, label="Sign", color="#4c72b0")
    ax.bar(x + width / 2, verification_means, width, label="Verify", color="#c44e52")
    ax.set_xticks(x)
    ax.set_xticklabels(CRYPTOS)
    ax.set_ylabel("Time (us)", fontsize=12)
    ax.set_title("Cryptographic Operation Timing", fontsize=13)
    ax.legend()
    ax.grid(True, alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(output_dir / "fig8_crypto_timing.png", dpi=200)
    plt.close(fig)
    print("Wrote fig8_crypto_timing.png")

    # Appendix C.3 security/PDR trade-off, preserving its security-level positions.
    security_bits = {"ECDSA": 0, "ML-DSA-44": 128, "ML-DSA-65": 192}
    xs = [security_bits[alg] for alg in CRYPTOS]
    ys = [float(one_overall_row(overall, alg)["PDR_pct_mean"]) for alg in CRYPTOS]
    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.plot(xs, ys, color="#333", alpha=0.4, linewidth=1.5, zorder=1)
    for index, algorithm in enumerate(CRYPTOS):
        ax.scatter(
            xs[index], ys[index], s=180, c=COLORS[algorithm],
            marker=MARKERS[algorithm], edgecolor="black", linewidth=1.5,
            zorder=2, label=algorithm,
        )
        ax.annotate(
            f"{algorithm}\n({xs[index]} bits, {ys[index]:.1f}%)",
            xy=(xs[index], ys[index]),
            xytext=(10, -20 if index == 0 else 15),
            textcoords="offset points",
            fontsize=9,
            fontweight="bold",
        )
    ax.set_xlabel("Quantum security (bits)", fontsize=12)
    ax.set_ylabel("PDR (%)", fontsize=12)
    ax.set_title("Security-Performance Trade-off", fontsize=13)
    ax.set_xticks([0, 128, 192])
    ax.set_xlim(-20, 220)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=10)
    fig.tight_layout()
    fig.savefig(output_dir / "fig4_18_tradeoff_pdr.png", dpi=200)
    plt.close(fig)
    print("Wrote fig4_18_tradeoff_pdr.png")

    # Appendix C.3 Pareto frontier: PDR against end-to-end delay.
    coordinates = []
    fig, ax = plt.subplots(figsize=(8, 5.5))
    for algorithm in CRYPTOS:
        row = one_overall_row(overall, algorithm)
        x_value = float(row["rtt_mean_ms_mean"])
        y_value = float(row["PDR_pct_mean"])
        coordinates.append((x_value, y_value))
        ax.scatter(
            x_value, y_value, s=220, c=COLORS[algorithm],
            marker=MARKERS[algorithm], edgecolor="black", linewidth=1.5,
            label=algorithm, zorder=3,
        )
        ax.annotate(
            f"{algorithm}\n({x_value:.0f} ms, {y_value:.1f}%)",
            xy=(x_value, y_value),
            xytext=(10, -25),
            textcoords="offset points",
            fontsize=9,
        )
    coordinates.sort()
    ax.plot(
        [point[0] for point in coordinates],
        [point[1] for point in coordinates],
        "--", color="#333", alpha=0.5,
    )
    ax.set_xlabel("E2E delay (ms)", fontsize=12)
    ax.set_ylabel("PDR (%)", fontsize=12)
    ax.set_title("Pareto Frontier (PDR vs Delay)", fontsize=13)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=10)
    fig.tight_layout()
    fig.savefig(output_dir / "fig4_19_pareto_pdr_delay.png", dpi=200)
    plt.close(fig)
    print("Wrote fig4_19_pareto_pdr_delay.png")

    # Appendix C.3 normalized five-metric comparison, with ECDSA normalized to 1.
    metric_names = [
        "PDR_pct", "rtt_mean_ms", "throughput_bps",
        "avg_energy_consumed", "routing_overhead_ratio",
    ]
    metric_colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"]
    x = np.arange(len(CRYPTOS))
    width = 0.15
    fig, ax = plt.subplots(figsize=(10, 6))
    for index, metric in enumerate(metric_names):
        values = np.array(
            [float(one_overall_row(overall, alg)[f"{metric}_mean"]) for alg in CRYPTOS],
            dtype=float,
        )
        if not np.isfinite(values).all() or values[0] == 0:
            raise SystemExit(f"Cannot normalize {metric} against the ECDSA reference")
        normalized = values / values[0]
        ax.bar(
            x + (index - 2) * width,
            normalized,
            width,
            label=metric,
            color=metric_colors[index],
            edgecolor="black",
            linewidth=0.5,
        )
    ax.axhline(1.0, color="black", linestyle="--", alpha=0.5)
    ax.set_xticks(x)
    ax.set_xticklabels(CRYPTOS)
    ax.set_ylabel("Relative to ECDSA (=1.0)", fontsize=12)
    ax.set_title("Normalized Multi-Metric Trade-off", fontsize=13)
    ax.legend(fontsize=9, loc="upper right")
    ax.grid(True, alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(output_dir / "fig4_20_multi_metric_tradeoff.png", dpi=200)
    plt.close(fig)
    print("Wrote fig4_20_multi_metric_tradeoff.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default="results/analysis")
    parser.add_argument("--output-dir", default="results/analysis/figures")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    per, overall, tests = load_inputs(input_dir)
    export_appendix_tables(per, overall, tests, input_dir)
    generate_figures(per, overall, output_dir)
    print(f"Generated the 10 Appendix C.3 figures in {output_dir}")
    print(f"Generated Appendix C.3 tables in {input_dir}")


if __name__ == "__main__":
    main()
