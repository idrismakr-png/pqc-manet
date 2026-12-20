#!/usr/bin/env python3
"""Regression tests for historical and INET 4.6 .sca RTT formats."""
from pathlib import Path
import math
import tempfile
import unittest

from scripts.extract_simulation_metrics import metadata, parse_file
from scripts.analyze_high_bandwidth import parse_sca as parse_highbw


class ScaMetricTests(unittest.TestCase):
    def write_temp(self, contents):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".sca", delete=False)
        tmp.write(contents)
        tmp.close()
        self.addCleanup(lambda: Path(tmp.name).unlink(missing_ok=True))
        return Path(tmp.name)

    def test_metadata_marks_unsigned_baseline(self):
        meta = metadata(Path("Unsigned_ScenarioA_25_rep1.sca"))
        self.assertEqual(meta["scenario"], "ScenarioA")
        self.assertEqual(meta["level"], "25")
        self.assertEqual(meta["crypto"], "Unsigned")

    def test_metadata_maps_legacy_dilithium_names(self):
        meta = metadata(Path("ScenarioB_10_Dilithium3_rep1.sca"))
        self.assertEqual(meta["scenario"], "ScenarioB")
        self.assertEqual(meta["level"], "10")
        self.assertEqual(meta["crypto"], "ML-DSA-65")

    def test_main_parser_reads_inet_statistic_rtt_in_seconds(self):
        path = self.write_temp("""\
scalar AODVNetwork.host[0].app[0] "Pings sent" 100
scalar AODVNetwork.host[0].app[0] pingRxSeq:count 80
statistic AODVNetwork.host[0].app[0] rtt:histogram
field count 80
field mean 0.900
field stddev 0.010
statistic AODVNetwork.host[0].app[0] rtt:stats
field count 80
field mean 0.125
field stddev 0.010
scalar AODVNetwork.host[0].energyStorage residualEnergyCapacity:last 98.5
scalar AODVNetwork.host[1].energyStorage residualEnergyCapacity:last 99.0
scalar AODVNetwork.host[0].aodv routing.totalRreqSent 10
scalar AODVNetwork.host[0].aodv routing.totalRrepSent 5
scalar AODVNetwork.host[0].aodv routing.totalRerrSent 1
scalar AODVNetwork.host[0].aodv pqc.totalSignCount 4
scalar AODVNetwork.host[0].aodv pqc.totalVerifyCount 8
scalar AODVNetwork.host[0].aodv pqc.totalSignTimeUs 40
scalar AODVNetwork.host[0].aodv pqc.totalVerifyTimeUs 80
scalar AODVNetwork.host[0].aodv pqc.totalCryptoEnergyJ 0.000012
""")
        metrics = parse_file(path)
        self.assertAlmostEqual(metrics["rtt_mean_ms"], 125.0)
        self.assertAlmostEqual(metrics["PDR_pct"], 80.0)
        self.assertAlmostEqual(metrics["avg_energy_consumed"], 1.25)
        self.assertAlmostEqual(metrics["routing_overhead_ratio"], 0.2)
        self.assertAlmostEqual(metrics["pqc_avg_sign_us"], 10.0)
        self.assertAlmostEqual(metrics["pqc_avg_verify_us"], 10.0)

    def test_main_parser_allows_zero_verification_in_sparse_seed(self):
        path = self.write_temp("""\\
scalar AODVNetwork.host[0].app[0] "Pings sent" 20
scalar AODVNetwork.host[0].app[0] pingRxSeq:count 0
scalar AODVNetwork.host[0].energyStorage residualEnergyCapacity:last 99.0
scalar AODVNetwork.host[0].aodv pqc.totalSignCount 1
scalar AODVNetwork.host[0].aodv pqc.totalVerifyCount 0
scalar AODVNetwork.host[0].aodv pqc.totalVerifyFailures 0
scalar AODVNetwork.host[0].aodv pqc.totalSignTimeUs 10
scalar AODVNetwork.host[0].aodv pqc.totalVerifyTimeUs 0
scalar AODVNetwork.host[0].aodv pqc.totalCryptoEnergyJ 0.000001
""")
        metrics = parse_file(path)
        self.assertEqual(metrics["pqc_sign_count"], 1)
        self.assertEqual(metrics["pqc_verify_count"], 0)
        self.assertTrue(math.isnan(metrics["pqc_avg_verify_us"]))

    def test_main_parser_prefers_historic_rtt_mean_scalar(self):
        path = self.write_temp("""\
scalar AODVNetwork.host[0].app[0] "Pings sent" 10
scalar AODVNetwork.host[0].app[0] pingRxSeq:count 10
scalar AODVNetwork.host[0].app[0] rttMeanMs 42.5
scalar AODVNetwork.host[0].energyStorage residualEnergyCapacity:last 99.0
""")
        metrics = parse_file(path)
        self.assertAlmostEqual(metrics["rtt_mean_ms"], 42.5)

    def test_high_bandwidth_parser_reads_rtt_statistic(self):
        lines = [
            'scalar AODVNetwork.host[0].app[0] "Pings sent" 100',
            'scalar AODVNetwork.host[0].app[0] pingRxSeq:count 90',
            'statistic AODVNetwork.host[0].app[0] rtt:histogram',
            'field count 90',
            'field mean 0.900',
            'statistic AODVNetwork.host[0].app[0] rtt:stats',
            'field count 90',
            'field mean 0.250',
            'scalar AODVNetwork.host[1].app[0] packetSent:count 10',
            'scalar AODVNetwork.host[49].app[0] packetReceived:count 8',
            'scalar AODVNetwork.host[49].app[0] packetReceived:sum(packetBytes) 4096',
        ]
        for i in range(50):
            lines.append(f'scalar AODVNetwork.host[{i}].energyStorage residualEnergyCapacity:last 99.0')
        lines.extend([
            'scalar AODVNetwork.host[0].aodv routing.totalRreqSent 2',
            'scalar AODVNetwork.host[0].aodv routing.totalRrepSent 3',
            'scalar AODVNetwork.host[0].aodv routing.totalRerrSent 1',
            'scalar AODVNetwork.host[0].aodv pqc.totalSignCount 1',
            'scalar AODVNetwork.host[0].aodv pqc.totalVerifyCount 2',
            'scalar AODVNetwork.host[0].aodv pqc.totalSignTimeUs 10',
            'scalar AODVNetwork.host[0].aodv pqc.totalVerifyTimeUs 20',
            'scalar AODVNetwork.host[0].aodv pqc.totalCryptoEnergyJ 0.000003',
        ])
        path = self.write_temp("\n".join(lines) + "\n")
        metrics = parse_highbw(path)
        self.assertAlmostEqual(metrics["rtt_mean_ms"], 250.0)
        self.assertAlmostEqual(metrics["udp_pdr_pct"], 80.0)
        self.assertAlmostEqual(metrics["avg_energy_consumed_j_per_node"], 1.0)
        self.assertAlmostEqual(metrics["routing_overhead_ratio_per_delivered_udp_packet"], 0.75)

if __name__ == "__main__":
    unittest.main()
