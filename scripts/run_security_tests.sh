#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/activate_lab.sh"
OQS_LIBDIR="$OQS_ROOT/lib"; [[ -d "$OQS_LIBDIR" ]] || OQS_LIBDIR="$OQS_ROOT/lib64"
OPENSSL_LIBDIR="$OPENSSL_ROOT_DIR/lib"; [[ -d "$OPENSSL_LIBDIR" ]] || OPENSSL_LIBDIR="$OPENSSL_ROOT_DIR/lib64"
[[ -f "$OQS_ROOT/include/oqs/oqs.h" ]] || { echo "Missing liboqs headers" >&2; exit 2; }
mkdir -p "$ROOT/results/security/experiment_A" "$ROOT/results/security/experiment_B" "$ROOT/.build"
CXX="${CXX:-g++}"
COMMON=(-std=c++17 -O2 -Wall -Wextra -I"$OQS_ROOT/include" -I"$OPENSSL_ROOT_DIR/include")
LIBS=(-L"$OQS_LIBDIR" -loqs -L"$OPENSSL_LIBDIR" -lcrypto -Wl,-rpath,"$OQS_LIBDIR" -Wl,-rpath,"$OPENSSL_LIBDIR")

"$CXX" "${COMMON[@]}" "$ROOT/docs/appendix_E1_test_experiment_a.cpp" "${LIBS[@]}" -o "$ROOT/.build/experiment_a"
"$CXX" "${COMMON[@]}" "$ROOT/docs/appendix_E2_test_synthetic_control.cpp" "${LIBS[@]}" -o "$ROOT/.build/experiment_b"

(
  cd "$ROOT/results/security/experiment_A"
  "$ROOT/.build/experiment_a" | tee experiment_a.log
)
(
  cd "$ROOT/results/security/experiment_B"
  "$ROOT/.build/experiment_b" | tee experiment_b.log
)

python3 - "$ROOT/results/security/experiment_A/experiment_a_results.csv" "$ROOT/results/security/experiment_B/experiment_b_results.csv" <<'PY'
import csv,sys
for path in sys.argv[1:]:
    with open(path,newline="") as f:
        rows=list(csv.DictReader(f))
    if len(rows)!=24:
        raise SystemExit(f"{path}: expected 24 cases, got {len(rows)}")
    failures=sum(r["test_pass"].lower()!="true" for r in rows)
    if "experiment_A" in path:
        if failures!=0: raise SystemExit(f"Experiment A: expected 0 mismatches, found {failures}")
        print("PASS: genuine ML-DSA-44 verifier = 24/24 expected outcomes")
    else:
        if failures!=10: raise SystemExit(f"Experiment B: expected 10 divergences, found {failures}")
        print("PASS: synthetic negative-control verifier diverges in 10/24 cases")
PY
