#!/usr/bin/env bash
# Apply the dissertation-specific source overlay to a clean INET Framework v4.6.0 tree.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OMNETPP_ROOT="${OMNETPP_ROOT:-$HOME/omnetpp-6.3.0}"
INET_ROOT="${INET_ROOT:-$HOME/inet-4.6.0}"
OQS_ROOT="${OQS_ROOT:-$HOME/.local/liboqs-0.11.0}"
OPENSSL_ROOT_DIR="${OPENSSL_ROOT_DIR:-$HOME/.local/openssl-3.0.13}"
JOBS="${JOBS:-4}"
BUILD="${1:---build}"

[[ -f "$OMNETPP_ROOT/setenv" ]] || { echo "OMNeT++ not found: $OMNETPP_ROOT" >&2; exit 2; }
[[ -f "$INET_ROOT/src/inet/routing/aodv/Aodv.cc" ]] || { echo "INET source tree not found: $INET_ROOT" >&2; exit 2; }
[[ -f "$OQS_ROOT/include/oqs/oqs.h" ]] || { echo "liboqs headers not found: $OQS_ROOT" >&2; exit 2; }
[[ -f "$OPENSSL_ROOT_DIR/include/openssl/evp.h" ]] || { echo "OpenSSL headers not found: $OPENSSL_ROOT_DIR" >&2; exit 2; }

# Refuse accidental application to an unpinned framework tree.
if [[ -d "$INET_ROOT/.git" ]]; then
  tag="$(git -C "$INET_ROOT" describe --tags --exact-match 2>/dev/null || true)"
  if [[ "$tag" != "v4.6.0" ]]; then
    echo "Expected INET tag v4.6.0, found '${tag:-untagged}'. Refusing to patch." >&2
    exit 2
  fi
fi

OVERLAY="$ROOT/patches/inet_overlay/inet"
echo "Applying PQC-MANET AODV and energy-storage overlay to INET 4.6.0..."
cp -f "$OVERLAY/src/inet/routing/aodv/Aodv.cc" "$INET_ROOT/src/inet/routing/aodv/Aodv.cc"
cp -f "$OVERLAY/src/inet/routing/aodv/Aodv.h" "$INET_ROOT/src/inet/routing/aodv/Aodv.h"
cp -f "$OVERLAY/src/inet/routing/aodv/Aodv.ned" "$INET_ROOT/src/inet/routing/aodv/Aodv.ned"
cp -f "$OVERLAY/src/inet/routing/aodv/AodvControlPackets.msg" "$INET_ROOT/src/inet/routing/aodv/AodvControlPackets.msg"
cp -f "$OVERLAY/src/inet/routing/aodv/AodvControlPacketsSerializer.cc" "$INET_ROOT/src/inet/routing/aodv/AodvControlPacketsSerializer.cc"
cp -f "$OVERLAY/src/inet/routing/aodv/AodvControlPacketsSerializer.h" "$INET_ROOT/src/inet/routing/aodv/AodvControlPacketsSerializer.h"
cp -f "$OVERLAY/src/inet/power/storage/SimpleEpEnergyStorage.h" "$INET_ROOT/src/inet/power/storage/SimpleEpEnergyStorage.h"
cp -f "$OVERLAY/src/inet/power/storage/SimpleEpEnergyStorage.cc" "$INET_ROOT/src/inet/power/storage/SimpleEpEnergyStorage.cc"

# INET's deep makemake build discovers .cc translation units, so use .cc suffixes.
for f in ISignatureScheme.h DilithiumScheme.h ECDSAScheme.h DilithiumScheme.cc ECDSAScheme.cc; do
  cp -f "$OVERLAY/src/inet/routing/aodv/$f" "$INET_ROOT/src/inet/routing/aodv/$f"
done

if [[ "$BUILD" == "--apply-only" ]]; then
  echo "Overlay applied. Re-run with --build to regenerate makefiles and compile INET."
  exit 0
fi

OQS_LIBDIR="$OQS_ROOT/lib"
[[ -d "$OQS_LIBDIR" ]] || OQS_LIBDIR="$OQS_ROOT/lib64"
OPENSSL_LIBDIR="$OPENSSL_ROOT_DIR/lib"
[[ -d "$OPENSSL_LIBDIR" ]] || OPENSSL_LIBDIR="$OPENSSL_ROOT_DIR/lib64"
[[ -d "$OQS_LIBDIR" ]] || { echo "liboqs library directory is missing." >&2; exit 2; }
[[ -d "$OPENSSL_LIBDIR" ]] || { echo "OpenSSL library directory is missing." >&2; exit 2; }

# Feed custom headers/libraries into INET's opp_makemake invocation.
# opp_makemake accepts -I/-L/-l directly but rejects raw -Wl options.
# Runtime shared-library locations are supplied by scripts/activate_lab.sh.
export EXTRA_MAKEMAKE_OPTIONS="-I$OQS_ROOT/include -I$OPENSSL_ROOT_DIR/include -L$OQS_LIBDIR -loqs -L$OPENSSL_LIBDIR -lcrypto"
# OMNeT++'s setenv references optional shell variables (e.g. IN_NIX_SHELL).
# Temporarily disable nounset while sourcing the upstream environment.
set +u
# shellcheck disable=SC1090
source "$OMNETPP_ROOT/setenv" -q
set -u
# INET's setenv refuses to run before bin/inet exists, so do not source it
# until after the first successful build.
cd "$INET_ROOT"
# A clean clone has no generated objects. On cached runners, retain existing
# objects and let make rebuild only sources whose timestamps changed after the
# dissertation overlay was copied into the INET tree. This preserves the exact
# source/flags while avoiding a complete multi-thousand-file rebuild per run.
make makefiles
make MODE=release -j"$JOBS"

test -x "$INET_ROOT/bin/inet" || { echo "INET build did not produce bin/inet." >&2; exit 1; }
echo "PQC-enabled INET 4.6.0 build completed: $INET_ROOT/bin/inet"
