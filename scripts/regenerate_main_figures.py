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
    output_dir.mkdir(parents=True, exist_ok=True)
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




def unsigned_config_for(scenario: str, level: object) -> str:
    """Map shared reference conditions to their single Appendix D.2 unsigned run."""
    value = int(level)
    if scenario == "ScenarioA":
        return f"Unsigned_ScenarioA_{value}"
    if scenario == "ScenarioB":
        return "Unsigned_ScenarioA_50" if value == 10 else f"Unsigned_ScenarioB_{value:02d}"
    if scenario == "ScenarioC":
        return "Unsigned_ScenarioA_50" if value == 4 else f"Unsigned_ScenarioC_{value:02d}"
    raise SystemExit(f"Unknown scenario for unsigned mapping: {scenario}")


def load_four_algorithm_summaries(
    input_dir: Path, signed: pd.DataFrame
) -> pd.DataFrame | None:
    """Combine signed per-condition summaries with matching unsigned rows for plotting only."""
    unsigned_path = input_dir / "unsigned_configuration_summary.csv"
    if not unsigned_path.is_file():
        print("Skipped Chapter Four Figures 4.8-4.14: unsigned summary CSV is not present")
        return None
    unsigned = pd.read_csv(unsigned_path)
    if len(unsigned) != 11 or unsigned["config"].nunique() != 11:
        raise SystemExit(
            f"Four-scheme Chapter Four plots require 11 unique unsigned conditions; "
            f"found {len(unsigned)} rows"
        )
    unsigned = unsigned.set_index("config")
    additions = []
    for scenario in ("ScenarioA", "ScenarioB", "ScenarioC"):
        levels = sorted(
            pd.to_numeric(
                signed.loc[signed["scenario"] == scenario, "level"], errors="raise"
            ).astype(int).unique().tolist()
        )
        for level in levels:
            key = unsigned_config_for(scenario, level)
            if key not in unsigned.index:
                raise SystemExit(f"Missing unsigned reference condition for {scenario} level {level}: {key}")
            source = unsigned.loc[key]
            row = source.to_dict()
            row.update({
                "scenario": scenario,
                "level": str(level),
                "crypto": "Unsigned AODV",
            })
            additions.append(row)
    combined = pd.concat([signed.copy(), pd.DataFrame(additions)], ignore_index=True)
    expected = {"Unsigned AODV", *CRYPTOS}
    if set(combined["crypto"].unique()) != expected:
        raise SystemExit("Four-scheme plot data must contain unsigned AODV and all three signed algorithms")
    return combined


def plot_five_panel_comparison(
    combined: pd.DataFrame,
    output_dir: Path,
    scenario: str,
    x_values: list[int],
    x_label: str,
    title: str,
    filename: str,
) -> None:
    """Rebuild the five network-performance panels used in Figures 4.8 and 4.9."""
    algorithm_order = ["Unsigned AODV", *CRYPTOS]
    colors = {
        "Unsigned AODV": "#1f77b4",
        "ECDSA": "#ff7f0e",
        "ML-DSA-44": "#2ca02c",
        "ML-DSA-65": "#d62728",
    }
    markers = {"Unsigned AODV": "o", "ECDSA": "s", "ML-DSA-44": "^", "ML-DSA-65": "D"}
    metric_specs = [
        ("PDR_pct", "Packet Delivery Ratio (%)"),
        ("rtt_mean_ms", "Mean Round-Trip Time (ms)"),
        ("throughput_bps", "Throughput (bps)"),
        ("routing_overhead_ratio", "Routing Overhead Ratio"),
        ("avg_energy_consumed", "Mean Energy (J/node)"),
    ]
    subset = combined[combined["scenario"] == scenario].copy()
    subset["x"] = pd.to_numeric(subset["level"], errors="raise").astype(int)
    if sorted(subset["x"].unique().tolist()) != sorted(x_values):
        raise SystemExit(
            f"{scenario}: {filename} expected x values {x_values}; "
            f"found {sorted(subset['x'].unique().tolist())}"
        )

    fig, axes = plt.subplots(2, 3, figsize=(12, 7))
    axes_flat = axes.ravel()
    for ax, (metric, panel_title) in zip(axes_flat[:5], metric_specs):
        for algorithm in algorithm_order:
            group = subset[subset["crypto"] == algorithm].sort_values("x")
            if len(group) != len(x_values):
                raise SystemExit(
                    f"{filename}: expected {len(x_values)} rows for {algorithm}, "
                    f"found {len(group)}"
                )
            y = group[f"{metric}_mean"].to_numpy(float)
            low = group[f"{metric}_lo"].to_numpy(float)
            high = group[f"{metric}_hi"].to_numpy(float)
            if not (np.isfinite(y).all() and np.isfinite(low).all() and np.isfinite(high).all()):
                raise SystemExit(f"{filename}: non-finite {metric} values for {algorithm}")
            ax.errorbar(
                group["x"].to_numpy(int),
                y,
                yerr=np.vstack([y - low, high - y]),
                marker=markers[algorithm],
                color=colors[algorithm],
                label=algorithm,
                linewidth=1.6,
                markersize=5,
                capsize=3,
            )
        ax.set_title(panel_title, fontsize=9)
        ax.set_xlabel(x_label, fontsize=8)
        ax.grid(True, alpha=0.25)
    axes_flat[5].axis("off")
    handles, labels = axes_flat[0].get_legend_handles_labels()
    axes_flat[5].legend(
        handles, labels, title="AODV Routing Scheme",
        loc="center", fontsize=9, title_fontsize=9,
    )
    fig.suptitle(title, fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / filename, dpi=200)
    plt.close(fig)
    print(f"Wrote {filename}")


def plot_mobility_metric(
    combined: pd.DataFrame,
    output_dir: Path,
    metric: str,
    y_label: str,
    title: str,
    filename: str,
) -> None:
    """Rebuild one four-scheme mobility figure with 95% confidence intervals."""
    algorithm_order = ["Unsigned AODV", *CRYPTOS]
    colors = {
        "Unsigned AODV": "#1f77b4",
        "ECDSA": "#ff7f0e",
        "ML-DSA-44": "#2ca02c",
        "ML-DSA-65": "#d62728",
    }
    markers = {"Unsigned AODV": "o", "ECDSA": "s", "ML-DSA-44": "^", "ML-DSA-65": "D"}
    subset = combined[combined["scenario"] == "ScenarioB"].copy()
    subset["x"] = pd.to_numeric(subset["level"], errors="raise").astype(int)
    expected_x = [0, 5, 10, 15, 20]
    if sorted(subset["x"].unique().tolist()) != expected_x:
        raise SystemExit(f"{filename}: expected mobility levels {expected_x}")
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    for algorithm in algorithm_order:
        group = subset[subset["crypto"] == algorithm].sort_values("x")
        if len(group) != 5:
            raise SystemExit(f"{filename}: expected five mobility rows for {algorithm}")
        y = group[f"{metric}_mean"].to_numpy(float)
        low = group[f"{metric}_lo"].to_numpy(float)
        high = group[f"{metric}_hi"].to_numpy(float)
        if not (np.isfinite(y).all() and np.isfinite(low).all() and np.isfinite(high).all()):
            raise SystemExit(f"{filename}: non-finite values for {algorithm}")
        ax.errorbar(
            group["x"].to_numpy(int), y,
            yerr=np.vstack([y - low, high - y]),
            marker=markers[algorithm], color=colors[algorithm],
            label=algorithm, linewidth=1.8, markersize=6, capsize=4,
        )
    ax.set_xlabel("Node Mobility Speed (m/s)")
    ax.set_ylabel(y_label)
    ax.set_title(title)
    ax.legend(title="AODV configuration", fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / filename, dpi=200)
    plt.close(fig)
    print(f"Wrote {filename}")


def generate_chapter_network_figures(
    input_dir: Path, signed: pd.DataFrame, output_dir: Path
) -> None:
    """Generate Chapter Four Figures 4.8-4.14 using separate signed/unsigned CIs."""
    combined = load_four_algorithm_summaries(input_dir, signed)
    if combined is None:
        return
    plot_five_panel_comparison(
        combined, output_dir, "ScenarioA", [25, 50, 75, 100],
        "Number of Nodes",
        "Scenario A: Network Performance Metrics Across Node Density (25–100 Nodes)",
        "fig4_8_node_density_comparison.png",
    )
    # The thesis chapter calls this Scenario B (Traffic); the methodology INI
    # calls the traffic family Scenario C. Preserve the chapter title and use
    # the ScenarioC source rows rather than renaming the experimental matrix.
    plot_five_panel_comparison(
        combined, output_dir, "ScenarioC", [1, 2, 4, 8],
        "Offered Traffic Load (packets/s)",
        "Scenario B: Network Performance Metrics Across Traffic Load (1–8 packets/s)",
        "fig4_9_traffic_variation_comparison.png",
    )
    mobility_specs = [
        ("avg_energy_consumed", "Average Energy Consumption (J/node)",
         "Average Energy Consumption under Mobility", "fig4_10_energy_vs_mobility.png"),
        ("PDR_pct", "Packet Delivery Ratio (%)",
         "Packet Delivery Ratio under Mobility", "fig4_11_pdr_vs_mobility.png"),
        ("routing_overhead_ratio", "Routing Overhead Ratio",
         "Routing Overhead under Mobility", "fig4_12_routing_overhead_vs_mobility.png"),
        ("rtt_mean_ms", "Mean Round-Trip Time (ms)",
         "Mean Round-Trip Time under Mobility", "fig4_13_rtt_vs_mobility.png"),
        ("throughput_bps", "Throughput (bps)",
         "Throughput under Mobility", "fig4_14_throughput_vs_mobility.png"),
    ]
    for spec in mobility_specs:
        plot_mobility_metric(combined, output_dir, *spec)


def generate_high_bandwidth_figure(input_dir: Path, output_dir: Path) -> None:
    """Rebuild Chapter Four Figure 4.15 from the separate fresh 50 Mbps dataset."""
    summary_path = (
        input_dir.parent / "high_bandwidth_50mbps" / "analysis"
        / "highbw_summary_mean_sd.csv"
    )
    if not summary_path.is_file():
        print("Skipped Figure 4.15: no 50 Mbps summary CSV is present")
        return

    frame = pd.read_csv(summary_path)
    algorithms = ["Unsigned", "ECDSA", "ML-DSA-44", "ML-DSA-65"]
    if set(frame["algorithm"].astype(str)) != set(algorithms) or len(frame) != 4:
        print("Skipped Figure 4.15: 50 Mbps data is a partial smoke-test set, not 4 x 3 runs")
        return
    if not (frame["n_repetitions"].astype(int) == 3).all():
        print("Skipped Figure 4.15: 50 Mbps data does not contain three repetitions per algorithm")
        return

    metrics = [
        ("udp_pdr_pct", "PDR (%)"),
        ("rtt_mean_ms", "Mean RTT (ms)"),
        ("udp_throughput_kbps", "Throughput (kbps)"),
        ("routing_overhead_ratio_per_delivered_udp_packet", "Routing overhead ratio"),
        ("avg_energy_consumed_j_per_node", "Energy consumption (J/node)"),
    ]
    colors = {
        "Unsigned": "#1f77b4",
        "ECDSA": "#ff7f0e",
        "ML-DSA-44": "#2ca02c",
        "ML-DSA-65": "#d62728",
    }
    indexed = frame.set_index("algorithm")
    x = np.arange(len(algorithms))
    fig, axes = plt.subplots(2, 3, figsize=(12, 7))
    axes_flat = axes.ravel()
    for ax, (metric, label) in zip(axes_flat, metrics):
        means = np.array([float(indexed.loc[a, f"{metric}_mean"]) for a in algorithms])
        deviations = np.array([float(indexed.loc[a, f"{metric}_sd"]) for a in algorithms])
        if not np.isfinite(means).all() or not np.isfinite(deviations).all():
            raise SystemExit(f"Figure 4.15 contains non-finite summary values for {metric}")
        if (deviations < 0).any():
            raise SystemExit(f"Figure 4.15 contains a negative standard deviation for {metric}")
        for index, algorithm in enumerate(algorithms):
            ax.errorbar(
                x[index], means[index], yerr=deviations[index],
                fmt="o", color=colors[algorithm], capsize=4,
                markersize=6, linewidth=1.5,
            )
        ax.set_xticks(x)
        ax.set_xticklabels(["Unsigned", "ECDSA", "ML-DSA-44", "ML-DSA-65"], rotation=15)
        ax.set_ylabel(label, fontsize=9)
        ax.grid(True, alpha=0.25, axis="y")
    axes_flat[-1].set_visible(False)
    fig.suptitle(
        "High-bandwidth experiment: network metrics at 10 m/s mobility "
        "(50 Mbps; mean ± SD, n = 3)",
        fontsize=12,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / "fig4_15_high_bandwidth_comparison.png", dpi=200)
    plt.close(fig)
    print("Wrote fig4_15_high_bandwidth_comparison.png")


def generate_verifier_figure(input_dir: Path, output_dir: Path) -> None:
    """Rebuild Chapter Four Figure 4.16 from the two Appendix E result CSVs."""
    security_root = input_dir.parent / "security"
    experiment_paths = [
        security_root / "experiment_A" / "experiment_a_results.csv",
        security_root / "experiment_B" / "experiment_b_results.csv",
    ]
    if not all(path.is_file() for path in experiment_paths):
        print("Skipped Figure 4.16: Appendix E result CSVs are not present")
        return

    counts = []
    for path in experiment_paths:
        rows = pd.read_csv(path)
        if len(rows) != 24 or "test_pass" not in rows.columns:
            raise SystemExit(f"{path}: Figure 4.16 requires exactly 24 result cases")
        passed = rows["test_pass"].astype(str).str.strip().str.lower().isin(
            {"true", "1", "yes"}
        )
        counts.append((int(passed.sum()), int((~passed).sum())))

    if counts != [(24, 0), (14, 10)]:
        raise SystemExit(
            f"Figure 4.16 expected Experiment A=(24,0), Experiment B=(14,10); got {counts}"
        )

    labels = ["Experiment A\n(ML-DSA-44)", "Experiment B\n(Synthetic Control)"]
    matched = np.array([value[0] for value in counts])
    diverged = np.array([value[1] for value in counts])
    x = np.arange(2)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(x, matched, label="Matched expected", color="#2ca02c")
    ax.bar(x, diverged, bottom=matched, label="Diverged", color="#d62728")
    for index in range(2):
        ax.text(
            x[index], matched[index] / 2, str(matched[index]),
            ha="center", va="center", fontweight="bold",
        )
        if diverged[index]:
            ax.text(
                x[index], matched[index] + diverged[index] / 2, str(diverged[index]),
                ha="center", va="center", color="white", fontweight="bold",
            )
        else:
            ax.text(
                x[index], matched[index] + 0.3, "0",
                ha="center", va="bottom", fontweight="bold",
            )
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Test cases")
    ax.set_ylim(0, 26)
    ax.set_title("Tamper resistance - Experiment A vs Experiment B")
    ax.legend()
    ax.grid(True, alpha=0.25, axis="y")
    fig.tight_layout()
    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / "fig4_16_tamper_resistance.png", dpi=200)
    plt.close(fig)
    print("Wrote fig4_16_tamper_resistance.png")



def generate_tamper_positions_figure(input_dir: Path, output_dir: Path) -> None:
    """Rebuild Chapter Four Figure 4.17 from the Appendix E.2 synthetic-control cases."""
    csv_path = (
        input_dir.parent / "security" / "experiment_B" / "experiment_b_results.csv"
    )
    if not csv_path.is_file():
        print("Skipped Figure 4.17: Appendix E.2 synthetic-control results are not present")
        return

    cases = pd.read_csv(csv_path)
    required = {
        "test_id", "expected_verification", "actual_verification",
        "signature_bytes", "test_pass",
    }
    missing = sorted(required - set(cases.columns))
    if missing:
        raise SystemExit(f"{csv_path}: missing fields required for Figure 4.17: {missing}")
    if len(cases) != 24:
        raise SystemExit(f"{csv_path}: Figure 4.17 requires all 24 Appendix E.2 cases")

    # These eight operations are specified directly in Appendix E.2:
    # S5a = final-byte flip; S5b = append 512 bytes; S6b = flip size-10;
    # T3 = middle-byte flip; T4/T5/T6 = 10/25/50% truncation boundaries;
    # T9 = zero-padding begins after the first 50% of the signature.
    # Positions are zero-based byte indices, or the first byte beyond a
    # retained/truncated prefix. They are not estimated from the printed plot.
    tamper_positions = [
        ("T3", 1210, "Bit flip at middle byte"),
        ("T4", 2178, "10% truncation boundary"),
        ("T5", 1815, "25% truncation boundary"),
        ("T6", 1210, "50% truncation boundary"),
        ("T9", 1210, "Zero-padding begins"),
        ("S6b", 2410, "In-transit flip (size - 10)"),
        ("S5a", 2419, "Final-byte flip"),
        ("S5b", 2420, "512-byte extension begins"),
    ]
    indexed = cases.set_index(cases["test_id"].astype(str))
    for test_id, position, description in tamper_positions:
        if test_id not in indexed.index:
            raise SystemExit(f"{csv_path}: missing Appendix E.2 tamper case {test_id}")
        row = indexed.loc[test_id]
        if isinstance(row, pd.DataFrame):
            raise SystemExit(f"{csv_path}: duplicate Appendix E.2 test case {test_id}")
        if str(row["expected_verification"]).upper() != "REJECTED":
            raise SystemExit(f"{test_id}: expected result must be REJECTED")
        if str(row["actual_verification"]).upper() != "ACCEPTED":
            raise SystemExit(f"{test_id}: Appendix E.2 synthetic control must ACCEPT this case")
        if int(row["signature_bytes"]) != 2420:
            raise SystemExit(f"{test_id}: expected a 2,420-byte ML-DSA-44 signature")
        if str(row["test_pass"]).strip().lower() == "true":
            raise SystemExit(f"{test_id}: expected an Appendix E.2 divergence")

    y_positions = [0.18, 0.42, 0.66, 0.90, 0.30, 0.54, 0.78, 0.06]
    fig, ax = plt.subplots(figsize=(11, 4.4))
    ax.barh(
        0.5, 1210, left=0, height=0.20,
        color="#63b36a", edgecolor="black", linewidth=0.8,
        label="Checked prefix (1,210 bytes = 50%)",
    )
    ax.barh(
        0.5, 1210, left=1210, height=0.20,
        color="#ef9a9a", edgecolor="black", linewidth=0.8,
        label="Not checked by synthetic verifier",
    )
    ax.text(605, 0.5, "CHECKED", ha="center", va="center",
            fontsize=9, color="white", fontweight="bold")
    ax.text(1815, 0.5, "NOT CHECKED", ha="center", va="center",
            fontsize=9, color="#5a1717", fontweight="bold")
    ax.axvline(1210, color="black", linestyle="--", linewidth=1.5)
    ax.text(1210, 1.03, "Prefix boundary\n1,210 B", ha="center", va="bottom", fontsize=8)

    for (test_id, position, description), y in zip(tamper_positions, y_positions):
        ax.scatter(
            [position], [y], marker="x", s=85, linewidths=2.0,
            color="#b51f2e", zorder=5,
        )
        ax.annotate(
            f"{test_id}: {position}",
            xy=(position, y),
            xytext=(4, 0),
            textcoords="offset points",
            fontsize=7,
            color="#7f101b",
            va="center",
        )

    ax.set_xlim(0, 3000)
    ax.set_ylim(-0.08, 1.24)
    ax.set_yticks([])
    ax.set_xlabel("Signature byte position (ML-DSA-44 signature = 2,420 bytes)")
    ax.set_title(
        "ML-DSA-44 signature (2,420 bytes): checked prefix and tamper positions"
    )
    ax.grid(True, axis="x", alpha=0.2)
    ax.legend(loc="lower right", fontsize=8, frameon=True)
    fig.tight_layout()
    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / "fig4_17_checked_prefix_tamper_positions.png", dpi=200)
    plt.close(fig)
    print("Wrote fig4_17_checked_prefix_tamper_positions.png")

def generate_supplementary_figures(input_dir: Path, signed: pd.DataFrame, output_dir: Path) -> None:
    """Generate data-driven Chapter Four figures not included in Appendix C.3."""
    generate_chapter_network_figures(input_dir, signed, output_dir)
    generate_high_bandwidth_figure(input_dir, output_dir)
    generate_verifier_figure(input_dir, output_dir)
    generate_tamper_positions_figure(input_dir, output_dir)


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
    generate_supplementary_figures(input_dir, per, output_dir)
    print(f"Generated the 11 Appendix C.3 figures and available data-driven supplementary figures in {output_dir}")
    print(f"Generated Appendix C.3 tables in {input_dir}")


if __name__ == "__main__":
    main()
