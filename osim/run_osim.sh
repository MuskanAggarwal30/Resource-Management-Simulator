#!/usr/bin/env bash
# run_osim.sh - Bash orchestration layer for the OS resource-management simulator.
#
#   1. snapshot the real host (CPUs, memory, load, process list)  -> JSON / trace
#   2. run the unit tests (textbook cross-checks)
#   3. run the full Python simulation                             -> report.md / results.json
#   4. run a multi-seed sweep and aggregate it                    -> aggregate.md
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

SEED=42 N=8 QUANTUM=3 SWEEP=5 OUT=out TRACE=0 TESTS=1

usage() {
  cat <<EOF
Usage: $0 [-s seed] [-n processes] [-q quantum] [-w sweep_runs] [-o outdir] [-t] [-T] [-h]
  -s  base random seed                 (default $SEED)
  -n  number of simulated processes    (default $N)
  -q  Round-Robin time quantum         (default $QUANTUM)
  -w  number of seeds in the sweep     (default $SWEEP, 0 = skip)
  -o  output directory                 (default $OUT)
  -t  replay the REAL host process table as the CPU workload
  -T  skip unit tests
EOF
}

while getopts "s:n:q:w:o:tTh" opt; do
  case $opt in
    s) SEED=$OPTARG ;; n) N=$OPTARG ;; q) QUANTUM=$OPTARG ;; w) SWEEP=$OPTARG ;;
    o) OUT=$OPTARG ;; t) TRACE=1 ;; T) TESTS=0 ;; h) usage; exit 0 ;; *) usage; exit 2 ;;
  esac
done

for v in SEED N QUANTUM SWEEP; do
  [[ ${!v} =~ ^[0-9]+$ ]] || { echo "error: $v must be a non-negative integer" >&2; exit 2; }
done
command -v python3 >/dev/null || { echo "error: python3 not found" >&2; exit 1; }

log() { printf '\n==> %s\n' "$*"; }
START=$(date +%s)
mkdir -p "$OUT"

# ---- 1. host snapshot ------------------------------------------------------
log "Collecting host snapshot"
meminfo() { awk -v k="$1" '$1 == k":" {print $2}' /proc/meminfo 2>/dev/null || true; }
MEM_TOTAL=$(meminfo MemTotal);   MEM_TOTAL=${MEM_TOTAL:-0}
MEM_AVAIL=$(meminfo MemAvailable); MEM_AVAIL=${MEM_AVAIL:-0}
LOAD=$(cut -d' ' -f1-3 /proc/loadavg 2>/dev/null || echo "n/a")
CPUS=$(nproc 2>/dev/null || echo 1)
PAGE=$(getconf PAGESIZE 2>/dev/null || echo 4096)
printf '{"hostname":"%s","kernel":"%s","cpus":%s,"mem_total_kb":%s,"mem_available_kb":%s,"load_avg":"%s","page_size":%s}\n' \
  "$(hostname 2>/dev/null || echo unknown)" "$(uname -r 2>/dev/null || echo unknown)" \
  "$CPUS" "$MEM_TOTAL" "$MEM_AVAIL" "$LOAD" "$PAGE" > "$OUT/host.json"
echo "    $CPUS CPU(s), $((MEM_TOTAL / 1024)) MiB RAM, load $LOAD"

TRACE_ARGS=()
if (( TRACE )); then
  # pid, nice, elapsed s, cpu s, rss KiB -> replayed as arrivals/bursts/priorities
  ps -eo pid=,ni=,etimes=,cputimes=,rss= 2>/dev/null | head -n 60 > "$OUT/host_trace.txt" || true
  if [[ -s $OUT/host_trace.txt ]]; then
    TRACE_ARGS=(--trace "$OUT/host_trace.txt")
    echo "    captured $(wc -l < "$OUT/host_trace.txt") live processes for replay"
  else
    echo "    ps unavailable - falling back to synthetic workload"
  fi
fi

# ---- 2. tests ----------------------------------------------------------------
if (( TESTS )); then
  log "Running unit tests"
  python3 -m unittest -q test_osim 2>&1 | tee "$OUT/tests.log"
fi

# ---- 3. main simulation -------------------------------------------------------
log "Running full simulation (seed $SEED)"
python3 osim.py all --seed "$SEED" -n "$N" --quantum "$QUANTUM" \
  --host "$OUT/host.json" "${TRACE_ARGS[@]}" --out "$OUT" --quiet
[[ -s $OUT/report.md ]] || { echo "error: report not generated" >&2; exit 1; }
echo "    wrote $OUT/report.md and $OUT/results.json"

# ---- 4. multi-seed sweep ------------------------------------------------------
if (( SWEEP > 0 )); then
  log "Multi-seed sweep ($SWEEP runs)"
  for ((i = 0; i < SWEEP; i++)); do
    python3 osim.py all --seed $((SEED + i)) -n "$N" --quantum "$QUANTUM" \
      --out "$OUT/sweep/seed_$((SEED + i))" --quiet
  done
  python3 osim.py aggregate "$OUT"/sweep/seed_*/results.json > "$OUT/aggregate.md"
  echo "    wrote $OUT/aggregate.md"
fi

# ---- summary --------------------------------------------------------------------
log "Key findings"
sed -n '/^## Key findings/,/^## 1\./p' "$OUT/report.md" | sed '$d'
(( SWEEP > 0 )) && { log "Aggregate"; cat "$OUT/aggregate.md"; }
log "Done in $(( $(date +%s) - START ))s - open $OUT/report.md for the full analysis"
