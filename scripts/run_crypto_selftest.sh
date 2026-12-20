#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/activate_lab.sh"
OQS_LIBDIR="$OQS_ROOT/lib"; [[ -d "$OQS_LIBDIR" ]] || OQS_LIBDIR="$OQS_ROOT/lib64"
OPENSSL_LIBDIR="$OPENSSL_ROOT_DIR/lib"; [[ -d "$OPENSSL_LIBDIR" ]] || OPENSSL_LIBDIR="$OPENSSL_ROOT_DIR/lib64"
mkdir -p "$ROOT/.build"
"${CXX:-g++}" -std=c++17 -O2 -Wall -Wextra \
  -I"$ROOT/src" -I"$OQS_ROOT/include" -I"$OPENSSL_ROOT_DIR/include" \
  "$ROOT/tests/crypto_wrapper_selftest.cpp" \
  "$ROOT/src/ECDSAScheme.cpp" "$ROOT/src/DilithiumScheme.cpp" \
  -L"$OQS_LIBDIR" -loqs -L"$OPENSSL_LIBDIR" -lcrypto \
  -Wl,-rpath,"$OQS_LIBDIR" -Wl,-rpath,"$OPENSSL_LIBDIR" \
  -o "$ROOT/.build/crypto_wrapper_selftest"
"$ROOT/.build/crypto_wrapper_selftest"
