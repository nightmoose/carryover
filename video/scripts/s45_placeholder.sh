#!/usr/bin/env bash
# Short stand-in used when the live agent tape has not been recorded.
# It does not claim to be a sped-up agent session.
set -euo pipefail
marks="${S45_MARKS:-/workspace/contextcon-plan/video/raw/s45_placeholder_marks.txt}"
mkdir -p "$(dirname "$marks")"
: > "$marks"
start_ns="$(date +%s%N)"
mark() {
  local now_ns
  now_ns="$(date +%s%N)"
  awk -v s="$start_ns" -v n="$now_ns" -v label="$1" 'BEGIN {
    printf "%.3f %s\n", (n - s) / 1000000000, label
  }' >> "$marks"
}

mark "SESSION_A"
echo "PLACEHOLDER — session A was not recorded in this build."
echo "The live tape is tapes/s45_sessions.tape"
echo "It runs: bash demo/run_demo.sh --fresh"
echo "Rebuild with RECORD_SESSIONS=1 to record the agents."
sleep 4
mark "SESSION_B"
echo
echo "PLACEHOLDER — session B was not recorded in this build."
echo "Agent B would start from a clean copy of the repo."
echo "Only the Meko datapack would carry the lesson."
sleep 4
mark "END"
