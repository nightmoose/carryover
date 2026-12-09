#!/usr/bin/env bash
# Replay the saved artifacts of the verified live run (Dec 9 01:46 ET).
# Prints the task, the model the agent wrote, and the checker result.
# Does not start agents and does not rewrite /workspace/carryover.
# MEKO_TOKEN is never read and never printed.
set -euo pipefail
cd /workspace/carryover
export PATH="${HOME}/.local/bin:${PATH}"
export PYTHONDONTWRITEBYTECODE=1

marks="${S45_MARKS:-/workspace/contextcon-plan/video/raw/s45_replay_marks.txt}"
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

# Hard-wrap at 100 columns. Break on spaces when possible. Redact tokens.
wrap_text() {
  python3 -c '
import re, sys
width = 100
token = re.compile(r"mko_tkn_[A-Za-z0-9_\-]+")
assigned = re.compile(r"MEKO_TOKEN=\S+")
for raw in sys.stdin:
    line = raw.rstrip("\n").replace("\t", "    ")
    line = token.sub("[redacted]", line)
    line = assigned.sub("MEKO_TOKEN=[redacted]", line)
    while len(line) > width:
        cut = line.rfind(" ", 0, width + 1)
        if cut <= 0:
            cut = width
        print(line[:cut].rstrip())
        line = line[cut:].lstrip()
    print(line)
'
}

show_file() {
  local pretty="$1"
  local path="$2"
  echo "$ ${pretty}"
  wrap_text < "$path"
}

# Same two numbers the verified run printed: introduced (changed files only)
# and the workspace total. Bare `check` also counts untouched seed models,
# so the introduced count uses --changed-since, matching demo/run_demo.sh.
summary_line() {
  python3 - "$1" << 'PY'
import json
import subprocess
import sys

repo = sys.argv[1]

def load(args):
    proc = subprocess.run(args, text=True, capture_output=True)
    if proc.returncode > 1:
        sys.stderr.write(proc.stderr)
        raise SystemExit(proc.returncode)
    return json.loads(proc.stdout or "[]")

base = ["python3", "-m", "carryover", "check", repo]
intro = load(base + ["--changed-since", "demo/warehouse", "--json"])
total = load(base + ["--json"])
print(f"introduced {len(intro)} violation(s); total {len(total)}")
PY
}

check_block() {
  local repo="$1"
  echo "$ python3 -m carryover check ${repo} --changed-since demo/warehouse"
  set +e
  python3 -m carryover check "$repo" --changed-since demo/warehouse 2>&1 | wrap_text
  set -e
  summary_line "$repo" | wrap_text
}

banner_a="Session 1 (cursor-grok) - output of the verified live run of Dec 9 01:46 ET (replay)"
banner_b="Session 2 (cursor-composer) - fresh copy of the repo; only Meko carries A's lesson (replay)"

mark "VIDEO_START"
mark "$banner_a"
echo "=== ${banner_a} ==="
sleep 2

echo
show_file "cat demo/tasks/session1.md" demo/tasks/session1.md
sleep 3

echo
show_file "cat out/ws/session-a/models/staging/stg_shop__orders.sql" \
  out/ws/session-a/models/staging/stg_shop__orders.sql
sleep 4

echo
check_block out/ws/session-a
sleep 3

mark "$banner_b"
clear || true
echo "=== ${banner_b} ==="
sleep 2

echo
show_file "cat demo/tasks/session2.md" demo/tasks/session2.md
sleep 3

echo
show_file "cat out/ws/session-b/models/staging/stg_shop__refunds.sql" \
  out/ws/session-b/models/staging/stg_shop__refunds.sql
sleep 4

echo
check_block out/ws/session-b
sleep 3

mark "END"
echo "replay complete"
