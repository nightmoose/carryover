#!/usr/bin/env bash
# Record the Carryover demo tapes and assemble carryover-demo.mp4.
# One vhs or ffmpeg job at a time, niced, so a shared box stays usable.
# Never runs `vhs publish`.
set -euo pipefail

cd "$(dirname "$0")"
export PATH="/home/box/opt/bin:${HOME}/.local/bin:${PATH}"

mkdir -p raw frames build
exec 9>raw/.build.lock
if ! flock -n 9; then
  echo "another build holds raw/.build.lock" >&2
  exit 1
fi

record() {
  local name="$1"
  echo "=== vhs tapes/${name}.tape ==="
  nice -n 10 vhs "tapes/${name}.tape"
}

if [[ "${SKIP_RECORD:-0}" != "1" ]]; then
  record s2_check
  record s3_init
  # REPLAY=1 shows the saved artifacts of a verified live run. It does not
  # start the agents. RECORD_SESSIONS=1 is the live tape and is unused here
  # because vhs hung on it. The placeholder remains the default otherwise.
  if [[ "${REPLAY:-0}" == "1" ]]; then
    record s45_replay
  elif [[ "${RECORD_SESSIONS:-0}" == "1" ]]; then
    record s45_sessions
  elif [[ ! -s raw/s45_sessions.mp4 ]]; then
    record s45_placeholder
  else
    echo "=== using existing raw/s45_sessions.mp4 (set RECORD_SESSIONS=1 to re-record) ==="
  fi
  record s67_trace
  record s8_bench
fi

nice -n 10 python3 scripts/assemble.py
nice -n 10 python3 scripts/scan_secrets.py

echo "done: $(pwd)/carryover-demo.mp4"
