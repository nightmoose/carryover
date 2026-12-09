#!/usr/bin/env bash
# Show the decision story, one decision card, the audit section, explain,
# then the two session check results. The explain id is read from out/trace.md.
# MEKO_TOKEN is never printed.
set -euo pipefail
cd /workspace/carryover
export PATH="${HOME}/.local/bin:${PATH}"
if [[ -z "${MEKO_TOKEN:-}" ]]; then
  MEKO_TOKEN="$(meko token)"
  export MEKO_TOKEN
fi

marks="${S67_MARKS:-/workspace/contextcon-plan/video/raw/s67_marks.txt}"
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

mark "TRACE"
echo '$ sed -n 1,12p out/trace.md'
sed -n '1,12p' out/trace.md
sleep 5

mark "CARD"
echo
echo '$ (decision card for the timezone lesson, from out/trace.md)'
awk '
  /^### Decision/ { n++; show=0 }
  n==2 && /^\*\*Plan:\*\*/ { exit }
  n==2 { show=1 }
  show { print }
' out/trace.md
sleep 12

mark "AUDIT"
echo
echo '$ (audit report, from out/trace.md)'
awk '/^# Audit report/,0' out/trace.md
sleep 6

id="$(awk '
  /TEAM LESSON PRJ-TZ-02 \(memory / {
    if (match($0, /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/)) {
      print substr($0, RSTART, RLENGTH)
      exit
    }
  }
' out/trace.md)"
dp="$(awk '/^Datapack: / { print $2; exit }' out/trace.md)"
if [[ -z "$id" || -z "$dp" ]]; then
  echo "could not read a decision id from out/trace.md" >&2
  exit 1
fi

mark "EXPLAIN"
echo
echo "$ python3 -m carryover explain ${id} --datapack ${dp}"
python3 -m carryover explain "$id" --datapack "$dp"
sleep 7

mark "CHECKS"
echo
echo '$ python3 -m carryover check out/ws/session-a --changed-since demo/warehouse'
python3 -m carryover check out/ws/session-a --changed-since demo/warehouse || true
echo '$ python3 -m carryover check out/ws/session-b --changed-since demo/warehouse'
python3 -m carryover check out/ws/session-b --changed-since demo/warehouse || true
sleep 5
mark "END"
