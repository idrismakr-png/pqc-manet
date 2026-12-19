#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/activate_lab.sh"

bash "$ROOT/scripts/check_environment.sh"
python3 "$ROOT/scripts/validate_project.py"
bash "$ROOT/scripts/run_crypto_selftest.sh"
bash "$ROOT/scripts/run_security_tests.sh"

# Signed main experiment: one seed for each algorithm.
bash "$ROOT/scripts/run_main_authenticated.sh" ScenarioA_25_ECDSA 1
bash "$ROOT/scripts/run_main_authenticated.sh" ScenarioA_25_Dilithium2 1
bash "$ROOT/scripts/run_main_authenticated.sh" ScenarioA_25_Dilithium3 1

# Unsigned baseline: one representative run.
bash "$ROOT/scripts/run_unsigned_aodv.sh" Unsigned_ScenarioA_25 1

# High-bandwidth mixed UDP/Ping traffic: one representative ECDSA run.
bash "$ROOT/scripts/run_high_bandwidth_50mbps.sh" HighBW50_ECDSA 1

python3 "$ROOT/scripts/extract_simulation_metrics.py" \
  --input "$ROOT/results/main_authenticated/raw" \
  --output "$ROOT/results/analysis/smoke_signed_per_repetition.csv" --allow-partial
python3 "$ROOT/scripts/extract_simulation_metrics.py" \
  --input "$ROOT/results/unsigned_aodv/raw" \
  --output "$ROOT/results/analysis/smoke_unsigned_per_repetition.csv" --allow-partial
python3 "$ROOT/scripts/analyze_high_bandwidth.py" --allow-partial
echo "PASS: signed/unsigned AODV runs, 50 Mbps UDP/Ping run, wrapper and verifier smoke tests."
