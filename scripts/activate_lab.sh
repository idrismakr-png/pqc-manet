#!/usr/bin/env bash
# Source this file from the project root or any directory.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
export PROJECT_ROOT
export OMNETPP_ROOT="${OMNETPP_ROOT:-$HOME/omnetpp-6.3.0}"
export INET_ROOT="${INET_ROOT:-$HOME/inet-4.6.0}"
export OPENSSL_ROOT_DIR="${OPENSSL_ROOT_DIR:-$HOME/.local/openssl-3.0.13}"
export OQS_ROOT="${OQS_ROOT:-$HOME/.local/liboqs-0.11.0}"
export PATH="$OMNETPP_ROOT/bin:$PATH"
export LD_LIBRARY_PATH="$OQS_ROOT/lib:$OQS_ROOT/lib64:$OPENSSL_ROOT_DIR/lib:$OPENSSL_ROOT_DIR/lib64:${LD_LIBRARY_PATH:-}"
export PKG_CONFIG_PATH="$OQS_ROOT/lib/pkgconfig:$OQS_ROOT/lib64/pkgconfig:$OPENSSL_ROOT_DIR/lib/pkgconfig:${PKG_CONFIG_PATH:-}"
# Upstream environment scripts reference optional variables that may be unset
# under this file's strict Bash mode. Relax nounset only during each source.
if [[ -f "$OMNETPP_ROOT/setenv" ]]; then
  set +u
  # shellcheck disable=SC1090
  source "$OMNETPP_ROOT/setenv" -q
  set -u
fi
if [[ -f "$INET_ROOT/setenv" ]]; then
  set +u
  # shellcheck disable=SC1090
  source "$INET_ROOT/setenv" -q
  set -u
fi
