#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/activate_lab.sh"
"$ROOT/scripts/check_environment.sh"
"$ROOT/scripts/run_crypto_selftest.sh"
# One deterministic-seed smoke repetition per cryptographic configuration.
"$ROOT/scripts/run_main_authenticated.sh" ScenarioA_25_ECDSA 1
"$ROOT/scripts/run_main_authenticated.sh" ScenarioA_25_Dilithium2 1
"$ROOT/scripts/run_main_authenticated.sh" ScenarioA_25_Dilithium3 1
python3 "$ROOT/scripts/extract_simulation_metrics.py" \
  --results-root "$ROOT/results/main_authenticated/raw" \
  --output "$ROOT/results/analysis/smoke_per_repetition.csv" \
  --allow-partial
test -s "$ROOT/results/analysis/smoke_per_repetition.csv"
echo "AODV smoke run completed for ECDSA, ML-DSA-44 and ML-DSA-65."
