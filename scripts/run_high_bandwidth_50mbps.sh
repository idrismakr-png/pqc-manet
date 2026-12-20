#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OMNETPP_ROOT="${OMNETPP_ROOT:-$HOME/omnetpp-6.3.0}"
INET_ROOT="${INET_ROOT:-$HOME/inet-4.6.0}"
INI_FILE="simulations/high_bandwidth_50mbps.ini"
OUT_ROOT="results/high_bandwidth_50mbps/raw"
REPS=3
CONFIG_FILTER="${1:-}"
REP_FILTER="${2:-}"
if [[ ! -f "$OMNETPP_ROOT/setenv" ]]; then echo "Missing $OMNETPP_ROOT/setenv (set OMNETPP_ROOT)" >&2; exit 2; fi
if [[ ! -f "$INET_ROOT/setenv" || ! -x "$INET_ROOT/bin/inet" ]]; then echo "Missing built INET at $INET_ROOT (set INET_ROOT and build INET first)" >&2; exit 2; fi
# shellcheck disable=SC1091
source "$ROOT/scripts/activate_lab.sh"
mkdir -p "$ROOT/$OUT_ROOT"
mapfile -t CONFIGS < <(grep -oP '^\[Config \K[^\]]+' "$ROOT/$INI_FILE")
if [[ -n "$CONFIG_FILTER" ]]; then
  mapfile -t CONFIGS < <(printf '%s\n' "${CONFIGS[@]}" | grep -Fx "$CONFIG_FILTER" || true)
  ((${#CONFIGS[@]})) || { echo "Unknown configuration: $CONFIG_FILTER" >&2; exit 2; }
fi
for config in "${CONFIGS[@]}"; do
  dir="$ROOT/$OUT_ROOT/$config"; mkdir -p "$dir"
  start=1; end=$REPS
  if [[ -n "$REP_FILTER" ]]; then start="$REP_FILTER"; end="$REP_FILTER"; fi
  for ((rep=start; rep<=end; rep++)); do
    out="$dir/${config}_rep${rep}.sca"
    log="$dir/${config}_rep${rep}.log"
    if [[ -s "$out" && -s "$log" ]] && tail -n 20 "$log" | grep -Fq 'End.' && ! grep -Fq '<!> Error:' "$log"; then
      echo "SKIP verified $config rep=$rep"
      continue
    fi
    rm -f "$out"
    echo "RUN $config rep=$rep/$REPS"
    (cd "$INET_ROOT/examples/aodv" && "$INET_ROOT/bin/inet" -u Cmdenv -c "$config" -f "$ROOT/$INI_FILE" \
      --cmdenv-express-mode=true --repeat=1 --seed-set="$rep" \
      --output-scalar-file="$out" > "$log" 2>&1)
    [[ -s "$out" ]] || { echo "Missing scalar output $out" >&2; exit 1; }
    tail -n 20 "$log" | grep -Fq 'End.' || { echo "Simulation did not finish normally; inspect $log" >&2; exit 1; }
    ! grep -Fq '<!> Error:' "$log" || { echo "Simulation error; inspect $log" >&2; exit 1; }
  done
done
echo "All selected configurations/repetitions processed."
