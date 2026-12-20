#!/usr/bin/env bash
# Complete thesis workload: 390 signed + 110 unsigned + 12 supplementary 50 Mbps
# simulations, plus crypto wrapper and 24-case security verification tests.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
source "$ROOT/scripts/activate_lab.sh"
PY="$ROOT/.venv/bin/python"
[[ -x "$PY" ]] || PY=python3

echo "== Project and environment validation =="
"$PY" "$ROOT/scripts/validate_project.py"
bash "$ROOT/scripts/check_environment.sh"

echo "== Cryptographic wrapper tests =="
bash "$ROOT/scripts/run_crypto_selftest.sh"

echo "== Standalone verification integrity experiments =="
bash "$ROOT/scripts/run_security_tests.sh"

echo "== 390 authenticated AODV runs (2 Mbps, 39 x 10) =="
bash "$ROOT/scripts/run_main_authenticated.sh"

echo "== 110 unsigned AODV baseline runs (11 x 10) =="
bash "$ROOT/scripts/run_unsigned_aodv.sh"

echo "== 12 supplementary high-bandwidth runs (50 Mbps, 4 x 3) =="
bash "$ROOT/scripts/run_high_bandwidth_50mbps.sh"

echo "== Validate full output completeness =="
"$PY" "$ROOT/scripts/verify_campaign_outputs.py"

echo "== Extract per-repetition records =="
"$PY" "$ROOT/scripts/extract_simulation_metrics.py" \
  --input "$ROOT/results/main_authenticated/raw" \
  --output "$ROOT/results/analysis/main_per_repetition.csv" --expected-runs 390
"$PY" "$ROOT/scripts/extract_simulation_metrics.py" \
  --input "$ROOT/results/unsigned_aodv/raw" \
  --output "$ROOT/results/analysis/unsigned_per_repetition.csv" --expected-runs 110

echo "== Appendix C.2/C.3 aggregation and paired tests =="
"$PY" "$ROOT/scripts/aggregate_main.py" \
  --input "$ROOT/results/analysis/main_per_repetition.csv" \
  --output-dir "$ROOT/results/analysis"
"$PY" "$ROOT/scripts/aggregate_unsigned.py" \
  --input "$ROOT/results/analysis/unsigned_per_repetition.csv" \
  --output-dir "$ROOT/results/analysis"
"$PY" "$ROOT/scripts/compare_signed_unsigned.py" \
  --signed "$ROOT/results/analysis/per_configuration_summary.csv" \
  --unsigned "$ROOT/results/analysis/unsigned_configuration_summary.csv" \
  --output "$ROOT/results/analysis/signed_vs_unsigned_comparison.csv"

echo "== Fresh reproduction vs dissertation-reported aggregate reference =="
"$PY" "$ROOT/scripts/compare_fresh_to_reported.py" \
  --fresh "$ROOT/results/analysis/overall_algorithm_summary.csv" \
  --reported "$ROOT/reference_results/main_algorithm_summary_reported.csv" \
  --output "$ROOT/results/analysis/fresh_vs_reported_main_summary.csv"

echo "== Appendix C.4 crypto-energy reconciliation =="
"$PY" "$ROOT/scripts/analyze_crypto_energy.py" \
  --input "$ROOT/results/main_authenticated/raw" \
  --output "$ROOT/results/analysis/crypto_energy_by_repetition.csv"

echo "== Supplementary 50 Mbps per-run metrics and descriptive statistics =="
"$PY" "$ROOT/scripts/analyze_high_bandwidth.py"
"$PY" "$ROOT/scripts/compare_fresh_highbw_to_archived.py" \
  --fresh "$ROOT/results/high_bandwidth_50mbps/analysis/highbw_summary_mean_sd.csv" \
  --reported "$ROOT/reference_results/high_bandwidth_udp_pdr_reported.csv" \
  --output "$ROOT/results/high_bandwidth_50mbps/analysis/fresh_vs_archived_udp_pdr.csv"

echo "== Regenerate tables and figures =="
"$PY" "$ROOT/scripts/regenerate_main_figures.py"

cat > "$ROOT/results/analysis/reproduction_manifest.txt" <<EOF
Source manuscript: latest December 2026 MPhil dissertation
OMNeT++: 6.3.0
INET: 4.6.0
liboqs: 0.11.0
OpenSSL: 3.0.13
Authenticated main: 39 configurations x 10 repetitions = 390 runs
Unsigned AODV: 11 Appendix D.2 conditions x 10 repetitions = 110 runs
High bandwidth: 4 configurations x 3 repetitions = 12 runs
Security: genuine ML-DSA-44 = 24/24; synthetic control divergences = 10/24
Main and high-bandwidth datasets are analysed separately.
EOF

echo "FULL THESIS EXPERIMENT CAMPAIGN COMPLETE."
echo "Outputs: results/analysis/ and results/high_bandwidth_50mbps/analysis/"
