#!/usr/bin/env bash
# Reproducible toolchain for the latest PQC-MANET dissertation.
# Intended for Ubuntu 24.04 LTS under WSL2 or GitHub Codespaces.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JOBS="${JOBS:-4}"
export JOBS
OMNETPP_ROOT="${OMNETPP_ROOT:-$HOME/omnetpp-6.3.0}"
INET_ROOT="${INET_ROOT:-$HOME/inet-4.6.0}"
OPENSSL_PREFIX="${OPENSSL_PREFIX:-$HOME/.local/openssl-3.0.13}"
OQS_PREFIX="${OQS_PREFIX:-$HOME/.local/liboqs-0.11.0}"
BUILD_ROOT="${BUILD_ROOT:-$HOME/.cache/pqc-manet-build}"
OMNETPP_HEADLESS="${OMNETPP_HEADLESS:-0}"

if [[ ! -f /etc/os-release ]]; then echo "Cannot identify Linux distribution." >&2; exit 2; fi
# shellcheck disable=SC1091
source /etc/os-release
if [[ "${ID:-}" != ubuntu || "${VERSION_ID:-}" != "24.04" ]]; then
  echo "This setup targets Ubuntu 24.04 LTS; detected ${PRETTY_NAME:-unknown}." >&2
  echo "Use a clean Ubuntu 24.04 WSL distro or Ubuntu 24.04 Codespace." >&2
  exit 2
fi
command -v sudo >/dev/null 2>&1 || { echo "sudo is required." >&2; exit 2; }

sudo apt-get update
PACKAGES=(
  build-essential gcc g++ make cmake ninja-build pkg-config ccache clang lld gdb lldb
  bison flex perl sed gawk python3 python3-pip python3-venv python3-dev
  git curl wget ca-certificates tar xz-utils unzip patch
  libxml2-dev zlib1g-dev doxygen graphviz xdg-utils libdw-dev
  libreadline-dev libncurses-dev libpcap-dev libzstd-dev
)
if [[ "$OMNETPP_HEADLESS" != "1" ]]; then
  PACKAGES+=(qt6-base-dev qt6-base-dev-tools qmake6 libqt6svg6 qt6-wayland
             libwebkit2gtk-4.1-0 libopenscenegraph-dev libgl1-mesa-dev libglu1-mesa-dev)
fi
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y "${PACKAGES[@]}"
sudo apt-get clean
mkdir -p "$BUILD_ROOT" "$HOME/.local"

# OpenSSL 3.0.13 is installed privately; it does not replace Ubuntu's system TLS library.
if [[ ! -x "$OPENSSL_PREFIX/bin/openssl" ]] || ! "$OPENSSL_PREFIX/bin/openssl" version | grep -q 'OpenSSL 3.0.13'; then
  mkdir -p "$BUILD_ROOT/openssl" && cd "$BUILD_ROOT/openssl"
  curl -fL --retry 3 -o openssl-3.0.13.tar.gz https://www.openssl.org/source/openssl-3.0.13.tar.gz
  echo "88525753f79d3bec27d2fa7c66aa0b92b3aa9498dafd93d7cfa4b3780cdae313  openssl-3.0.13.tar.gz" | sha256sum -c -
  rm -rf openssl-3.0.13 && tar -xzf openssl-3.0.13.tar.gz && cd openssl-3.0.13
  ./Configure --prefix="$OPENSSL_PREFIX" --openssldir="$OPENSSL_PREFIX/ssl" shared zlib
  make -j"$JOBS" && make install_sw
fi

# liboqs 0.11.0 is pinned because this is the version recorded by the dissertation.
if [[ ! -f "$OQS_PREFIX/include/oqs/oqs.h" ]]; then
  if [[ ! -d "$BUILD_ROOT/liboqs-0.11.0/.git" ]]; then
    rm -rf "$BUILD_ROOT/liboqs-0.11.0"
    git clone --depth 1 --branch 0.11.0 https://github.com/open-quantum-safe/liboqs.git "$BUILD_ROOT/liboqs-0.11.0"
  fi
  cmake -S "$BUILD_ROOT/liboqs-0.11.0" -B "$BUILD_ROOT/liboqs-0.11.0/build" -GNinja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$OQS_PREFIX" \
    -DBUILD_SHARED_LIBS=ON -DOQS_BUILD_ONLY_LIB=ON \
    "-DOQS_MINIMAL_BUILD=SIG_ml_dsa_44;SIG_ml_dsa_65" \
    -DOQS_USE_OPENSSL=ON -DOPENSSL_ROOT_DIR="$OPENSSL_PREFIX"
  cmake --build "$BUILD_ROOT/liboqs-0.11.0/build" --parallel "$JOBS"
  cmake --install "$BUILD_ROOT/liboqs-0.11.0/build"
fi

# OMNeT++ 6.3.0 official x86_64 binary/source distribution, checksum-verified.
if [[ ! -f "$OMNETPP_ROOT/setenv" ]]; then
  if [[ -e "$OMNETPP_ROOT" ]]; then
    echo "OMNeT++ target path exists but has no setenv: $OMNETPP_ROOT" >&2
    echo "Move/remove the incomplete directory or set OMNETPP_ROOT to a clean path." >&2
    exit 2
  fi
  mkdir -p "$BUILD_ROOT/omnetpp" && cd "$BUILD_ROOT/omnetpp"
  curl -fL --retry 3 -o omnetpp-6.3.0-linux-x86_64.tgz \
    https://github.com/omnetpp/omnetpp/releases/download/omnetpp-6.3.0/omnetpp-6.3.0-linux-x86_64.tgz
  echo "86137d49f8fc2be2b14c451c7a7bdd9a727b5f233333b8013084e31ea0e62d88  omnetpp-6.3.0-linux-x86_64.tgz" | sha256sum -c -
  tar -xzf omnetpp-6.3.0-linux-x86_64.tgz
  extracted="$(find . -maxdepth 2 -type f -name install.sh -print -quit | xargs -r dirname)"
  [[ -n "$extracted" ]] || { echo "Could not find OMNeT++ install.sh." >&2; exit 1; }
  mkdir -p "$(dirname "$OMNETPP_ROOT")"
  [[ "$extracted" == "$OMNETPP_ROOT" ]] || mv "$extracted" "$OMNETPP_ROOT"
  cd "$OMNETPP_ROOT"
  # Limit the upstream installer build to the same job count used by the lab.
  # Only the release runtime is required for Cmdenv simulations; skipping
  # the unused debug build materially reduces clean-worker setup time.
  # The thesis simulations use Cmdenv only. Build OMNeT++ 6.3.0's runtime
  # libraries and message/NED tools, but skip unused GUI, scave, layout,
  # eventlog and sample applications. This retains opp_run, opp_msgc and
  # the libraries required by the headless INET AODV simulations.
  grep -Fqx 'BASE=common layout eventlog scave nedxml sim envir cmdenv utils' Makefile || {
    echo "Unexpected OMNeT++ 6.3.0 base-component list; refusing an unreviewed runtime build." >&2
    exit 2
  }
  sed -i 's/^BASE=common layout eventlog scave nedxml sim envir cmdenv utils$/BASE=common nedxml sim envir cmdenv utils/' Makefile
  grep -Fqx 'BASE=common nedxml sim envir cmdenv utils' Makefile || {
    echo "Could not configure the required Cmdenv runtime build." >&2
    exit 2
  }
  sed -i 's/echo_run make -j16/echo_run make MODE=release base -j${JOBS:-4}/' install.sh
  grep -Fq 'echo_run make MODE=release base -j${JOBS:-4}' install.sh || {
    echo "Could not configure the OMNeT++ Cmdenv-only build command." >&2
    exit 2
  }
  # The OMNeT++ configure script prefers Clang by default when installed.
  # GCC is fully supported and installed above. The CI workflow sets JOBS=4
  # to use the available Ubuntu runner cores for the pinned release build.
  export PREFER_CLANG=no
  export CC=gcc
  export CXX=g++
  if [[ "$OMNETPP_HEADLESS" == "1" ]]; then ./install.sh -y --no-gui --no-3d; else ./install.sh -y; fi
  unset PREFER_CLANG CC CXX
fi

# INET 4.6.0 is the compatible framework version stated in the dissertation.
if [[ ! -f "$INET_ROOT/src/inet/common/INETDefs.h" && ! -f "$INET_ROOT/src/inet/INETDefs.h" ]]; then
  [[ ! -e "$INET_ROOT" ]] || { echo "INET_ROOT exists but is not a recognised INET source tree: $INET_ROOT" >&2; exit 2; }
  git clone --depth 1 --branch v4.6.0 https://github.com/inet-framework/inet.git "$INET_ROOT"
fi
# Create the project Python environment before the integration/build check.
python3 -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/python" -m pip install --upgrade pip
"$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements-analysis.txt"

# Apply the research AODV, packet-message and energy-storage changes and build
# INET 4.6.0 in one step. This produces the executable needed by the runners.
OMNETPP_ROOT="$OMNETPP_ROOT" INET_ROOT="$INET_ROOT" \
OPENSSL_ROOT_DIR="$OPENSSL_PREFIX" OQS_ROOT="$OQS_PREFIX" JOBS="$JOBS" \
  bash "$ROOT/scripts/apply_inet_research_patch.sh" --build


cat <<EOF
Provisioning completed.
  OMNeT++ : $OMNETPP_ROOT (6.3.0)
  INET    : $INET_ROOT (4.6.0)
  OpenSSL : $OPENSSL_PREFIX (3.0.13)
  liboqs  : $OQS_PREFIX (0.11.0)

Next:
  cd "$ROOT"
  source scripts/activate_lab.sh
  ./scripts/check_environment.sh
  ./scripts/run_aodv_smoke.sh

The installer applies the checked-in INET 4.6.0 research overlay before compiling INET.
EOF
