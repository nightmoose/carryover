#!/usr/bin/env bash
# Live two-agent demo for tapes/s45_sessions.tape.
# Env matches /workspace/contextcon-plan/run-demo3.sh, but stdout stays on the
# terminal (that file redirected to a log because it was a background run).
# MEKO_TOKEN is taken from `meko token` when unset, and is never printed.
set -euo pipefail
cd /workspace/carryover
export PATH="${HOME}/.local/bin:${PATH}"

if [[ -z "${MEKO_TOKEN:-}" ]]; then
  MEKO_TOKEN="$(meko token)"
  export MEKO_TOKEN
fi

export CURSOR_AGENT="${CURSOR_AGENT:-/home/box/.local/share/cursor-agent/versions/2026.12.04-3564be9/cursor-agent}"
export AGENT_A_CMD='"$CURSOR_AGENT" -p "$(cat {prompt_file})" --model grok-4.7-medium-fast --output-format json --trust --approve-mcps --force'
export AGENT_B_ID="${AGENT_B_ID:-cursor-composer}"
export AGENT_B_KIND="${AGENT_B_KIND:-cursor}"
export AGENT_B_CMD='"$CURSOR_AGENT" -p "$(cat {prompt_file})" --model composer-2.5 --output-format json --trust --approve-mcps --force'

marks="${S45_MARKS:-/workspace/contextcon-plan/video/raw/s45_marks.txt}"
mkdir -p "$(dirname "$marks")"
: > "$marks"
start_ns="$(date +%s%N)"

mark_line() {
  local now_ns line
  now_ns="$(date +%s%N)"
  line="$1"
  awk -v s="$start_ns" -v n="$now_ns" -v line="$line" 'BEGIN {
    printf "%.3f %s\n", (n - s) / 1000000000, line
  }' >> "$marks"
}

# First visible line. The tape stays hidden until this shows, so mark 0
# lines up with the start of raw/s45_sessions.mp4.
echo '$ bash demo/run_demo.sh --fresh'
mark_line "VIDEO_START"

set +e
stdbuf -oL -eL bash demo/run_demo.sh --fresh 2>&1 | while IFS= read -r line || [[ -n "$line" ]]; do
  printf '%s\n' "$line"
  if [[ "$line" == *==========* ]]; then
    now_ns="$(date +%s%N)"
    awk -v s="$start_ns" -v n="$now_ns" -v line="$line" 'BEGIN {
      printf "%.3f %s\n", (n - s) / 1000000000, line
    }' >> "$marks"
  fi
done
status="${PIPESTATUS[0]}"
set -e
exit "$status"
