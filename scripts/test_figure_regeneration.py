"""Regression test for the thesis Appendix C.3 table and figure generator."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scripts.regenerate_main_figures import (
    CRYPTOS, METRICS, export_appendix_tables, generate_figures, generate_supplementary_figures, load_inputs,
)


class FigureRegenerationTests(unittest.TestCase):
    def test_appendix_c3_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            results_root = root / "results"
            analysis_dir = results_root / "analysis"
            analysis_dir.mkdir(parents=True)
            scenario_levels = {
                "ScenarioA": ["25", "50", "75", "100"],
                "ScenarioB": ["00", "05", "10", "15", "20"],
                "ScenarioC": ["01", "02", "04", "08"],
            }
            base = {
                "PDR_pct": 70.0, "rtt_mean_ms": 900.0, "throughput_bps": 1000.0,
                "avg_energy_consumed": 1.4, "routing_overhead_ratio": 24.0,
                "pqc_avg_sign_us": 150.0, "pqc_avg_verify_us": 80.0,
            }
            rows = []
            for scenario, levels in scenario_levels.items():
                for level_index, level in enumerate(levels):
                    for algorithm_index, algorithm in enumerate(CRYPTOS):
                        row = {
                            "config": f"{scenario}_{level}_{algorithm}",
                            "scenario": scenario, "level": level,
                            "crypto": algorithm, "n": 10,
                        }
                        for metric in METRICS:
                            mean = base[metric] + 3 * algorithm_index + 0.2 * level_index
                            row[f"{metric}_mean"] = mean
                            row[f"{metric}_sd"] = 0.25
                            row[f"{metric}_lo"] = mean - 0.1
                            row[f"{metric}_hi"] = mean + 0.1
                        rows.append(row)
            per = pd.DataFrame(rows)
            overall_rows = []
            for algorithm in CRYPTOS:
                subset = per[per.crypto == algorithm]
                row = {"crypto": algorithm, "n_configs": 13}
                for metric in METRICS:
                    mean = float(subset[f"{metric}_mean"].mean())
                    row.update({
                        f"{metric}_mean": mean, f"{metric}_sd": 0.25,
                        f"{metric}_lo": mean - 0.1, f"{metric}_hi": mean + 0.1,
                    })
                overall_rows.append(row)
            overall = pd.DataFrame(overall_rows)

            test_rows = []
            for left, right in (
                ("ECDSA", "ML-DSA-44"), ("ECDSA", "ML-DSA-65"),
                ("ML-DSA-44", "ML-DSA-65"),
            ):
                for metric in METRICS:
                    a = float(overall.loc[overall.crypto == left, f"{metric}_mean"].iloc[0])
                    b = float(overall.loc[overall.crypto == right, f"{metric}_mean"].iloc[0])
                    test_rows.append({
                        "comparison": f"{left} vs {right}", "metric": metric,
                        "n_pairs": 13, "mean_left": a, "mean_right": b,
                        "mean_difference_left_minus_right": a - b,
                        "t_stat": 2.5, "p_value": 0.02, "significant_p05": True,
                    })
            tests = pd.DataFrame(test_rows)
            per.to_csv(analysis_dir / "per_configuration_summary.csv", index=False)
            overall.to_csv(analysis_dir / "overall_algorithm_summary.csv", index=False)
            tests.to_csv(analysis_dir / "paired_t_tests.csv", index=False)

            loaded_per, loaded_overall, loaded_tests = load_inputs(analysis_dir)
            export_appendix_tables(loaded_per, loaded_overall, loaded_tests, analysis_dir)
            self.assertEqual(len(pd.read_csv(analysis_dir / "summary_means_ci.csv")), 39)
            self.assertEqual(len(pd.read_csv(analysis_dir / "table_ScenarioA.csv")), 12)
            self.assertEqual(len(pd.read_csv(analysis_dir / "table_ScenarioB.csv")), 15)
            self.assertEqual(len(pd.read_csv(analysis_dir / "table_ScenarioC.csv")), 12)
            self.assertEqual(len(pd.read_csv(analysis_dir / "table_overall.csv")), 3)
            self.assertEqual(len(pd.read_csv(analysis_dir / "table_ttests.csv")), 21)

            # Eleven Appendix D.2 unsigned baseline conditions; common B10/C04
            # observations reuse the single ScenarioA_50 physical condition.
            unsigned_specs = [
                ("ScenarioA", "25"), ("ScenarioA", "50"), ("ScenarioA", "75"), ("ScenarioA", "100"),
                ("ScenarioB", "00"), ("ScenarioB", "05"), ("ScenarioB", "15"), ("ScenarioB", "20"),
                ("ScenarioC", "01"), ("ScenarioC", "02"), ("ScenarioC", "08"),
            ]
            unsigned_rows = []
            for scenario, level in unsigned_specs:
                row = {"config": f"Unsigned_{scenario}_{level}", "scenario": scenario, "level": level, "n": 10}
                for metric in METRICS[:5]:
                    mean = base[metric]
                    row[f"{metric}_mean"] = mean
                    row[f"{metric}_sd"] = 0.25
                    row[f"{metric}_lo"] = mean - 0.1
                    row[f"{metric}_hi"] = mean + 0.1
                unsigned_rows.append(row)
            pd.DataFrame(unsigned_rows).to_csv(
                analysis_dir / "unsigned_configuration_summary.csv", index=False
            )

            # Chapter Four Figure 4.15 uses its separate four-algorithm, 3-repetition data.
            highbw_dir = results_root / "high_bandwidth_50mbps" / "analysis"
            highbw_dir.mkdir(parents=True)
            highbw_metrics = [
                "udp_pdr_pct", "rtt_mean_ms", "udp_throughput_kbps",
                "routing_overhead_ratio_per_delivered_udp_packet",
                "avg_energy_consumed_j_per_node",
            ]
            highbw_rows = []
            for alg_index, algorithm in enumerate(("Unsigned", "ECDSA", "ML-DSA-44", "ML-DSA-65")):
                row = {"algorithm": algorithm, "n_repetitions": 3}
                for metric in highbw_metrics:
                    row[f"{metric}_mean"] = 10.0 + alg_index
                    row[f"{metric}_sd"] = 0.5
                highbw_rows.append(row)
            pd.DataFrame(highbw_rows).to_csv(highbw_dir / "highbw_summary_mean_sd.csv", index=False)

            # Figure 4.16 is derived from the two Appendix E case-result CSVs.
            for experiment, passed in (("experiment_A", 24), ("experiment_B", 14)):
                security_dir = results_root / "security" / experiment
                security_dir.mkdir(parents=True)
                if experiment == "experiment_A":
                    security_rows = pd.DataFrame({
                        "test_id": [f"A{i:02d}" for i in range(24)],
                        "test_pass": [True] * 24,
                    })
                else:
                    case_ids = [
                        "S1a", "S1b", "S2a", "S2b", "S2c", "S2d", "S3", "S4",
                        "S5a", "S5b", "S5c", "S5d", "S6a", "S6b",
                        "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10",
                    ]
                    diverged = {"S1b", "S5a", "S5b", "S6b", "T3", "T4", "T5", "T6", "T9", "T10"}
                    security_rows = pd.DataFrame({
                        "test_id": case_ids,
                        "signature_bytes": [2420] * 24,
                        "expected_verification": [
                            "REJECTED" if test_id in diverged else "ACCEPTED"
                            for test_id in case_ids
                        ],
                        "actual_verification": [
                            "ACCEPTED" if test_id in diverged else
                            ("REJECTED" if test_id in {"S2a", "S2b", "S2c", "S2d", "S3", "S4", "S5c", "S5d", "T2", "T7", "T8"} else "ACCEPTED")
                            for test_id in case_ids
                        ],
                        "test_pass": [test_id not in diverged for test_id in case_ids],
                    })
                    self.assertEqual(int(security_rows["test_pass"].sum()), passed)
                security_rows.to_csv(
                    security_dir / ("experiment_a_results.csv" if experiment == "experiment_A"
                                    else "experiment_b_results.csv"),
                    index=False,
                )

            output = root / "figures"
            generate_figures(loaded_per, loaded_overall, output)
            generate_supplementary_figures(analysis_dir, loaded_per, output)
            expected = {
                "fig1_pdr_vs_density.png", "fig2_pdr_vs_mobility.png",
                "fig3_pdr_vs_traffic.png", "fig4_delay_vs_density.png",
                "fig5_energy_vs_density.png", "fig6_throughput_vs_density.png",
                "fig7_routing_overhead_vs_density.png", "fig8_crypto_timing.png",
                "fig4_18_tradeoff_pdr.png", "fig4_19_pareto_pdr_delay.png",
                "fig4_20_multi_metric_tradeoff.png", "fig4_15_high_bandwidth_comparison.png",
                "fig4_16_tamper_resistance.png", "fig4_17_checked_prefix_tamper_positions.png",
                "fig4_8_node_density_comparison.png", "fig4_9_traffic_variation_comparison.png",
                "fig4_10_energy_vs_mobility.png", "fig4_11_pdr_vs_mobility.png",
                "fig4_12_routing_overhead_vs_mobility.png", "fig4_13_rtt_vs_mobility.png",
                "fig4_14_throughput_vs_mobility.png",
            }
            self.assertEqual({p.name for p in output.glob("*.png")}, expected)
            self.assertTrue(all((output / name).stat().st_size > 0 for name in expected))


if __name__ == "__main__":
    unittest.main()
