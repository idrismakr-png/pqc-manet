#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT/scripts/activate_lab.sh"
fail=0
check_path() { if [[ -e "$1" ]]; then printf 'OK   %s\n' "$1"; else printf 'MISS %s\n' "$1"; fail=1; fi; }
check_path "$OMNETPP_ROOT/setenv"
check_path "$INET_ROOT/bin/inet"
check_path "$OPENSSL_ROOT_DIR/bin/openssl"
check_path "$OQS_ROOT/include/oqs/oqs.h"
if [[ -x "$OPENSSL_ROOT_DIR/bin/openssl" ]]; then
  "$OPENSSL_ROOT_DIR/bin/openssl" version
  "$OPENSSL_ROOT_DIR/bin/openssl" version | grep -q 'OpenSSL 3.0.13' || { echo 'Unexpected OpenSSL version' >&2; fail=1; }
fi
if command -v opp_run >/dev/null 2>&1; then echo "OMNeT++ command: $(command -v opp_run)"; else echo 'opp_run not in PATH' >&2; fail=1; fi
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  "$ROOT/.venv/bin/python" -c 'import numpy,pandas,scipy,matplotlib; print("Python analysis packages OK")'
else
  echo 'Project .venv is missing; run scripts/provision_ubuntu_24_04.sh' >&2; fail=1
fi
exit "$fail"
