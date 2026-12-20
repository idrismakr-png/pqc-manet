"""Regression test for the thesis Appendix C.3 table and figure generator."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scripts.regenerate_main_figures import (
    CRYPTOS, METRICS, export_appendix_tables, generate_figures, load_inputs,
)


class FigureRegenerationTests(unittest.TestCase):
    def test_appendix_c3_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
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
            per.to_csv(root / "per_configuration_summary.csv", index=False)
            overall.to_csv(root / "overall_algorithm_summary.csv", index=False)
            tests.to_csv(root / "paired_t_tests.csv", index=False)

            loaded_per, loaded_overall, loaded_tests = load_inputs(root)
            export_appendix_tables(loaded_per, loaded_overall, loaded_tests, root)
            self.assertEqual(len(pd.read_csv(root / "summary_means_ci.csv")), 39)
            self.assertEqual(len(pd.read_csv(root / "table_ScenarioA.csv")), 12)
            self.assertEqual(len(pd.read_csv(root / "table_ScenarioB.csv")), 15)
            self.assertEqual(len(pd.read_csv(root / "table_ScenarioC.csv")), 12)
            self.assertEqual(len(pd.read_csv(root / "table_overall.csv")), 3)
            self.assertEqual(len(pd.read_csv(root / "table_ttests.csv")), 21)

            output = root / "figures"
            generate_figures(loaded_per, loaded_overall, output)
            expected = {
                "fig1_pdr_vs_density.png", "fig2_pdr_vs_mobility.png",
                "fig3_pdr_vs_traffic.png", "fig4_delay_vs_density.png",
                "fig5_energy_vs_density.png", "fig6_throughput_vs_density.png",
                "fig7_routing_overhead_vs_density.png", "fig8_crypto_timing.png",
                "fig4_18_tradeoff_pdr.png", "fig4_19_pareto_pdr_delay.png",
                "fig4_20_multi_metric_tradeoff.png",
            }
            self.assertEqual({p.name for p in output.glob("*.png")}, expected)
            self.assertTrue(all((output / name).stat().st_size > 0 for name in expected))


if __name__ == "__main__":
    unittest.main()
