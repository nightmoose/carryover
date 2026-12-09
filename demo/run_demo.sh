#!/usr/bin/env bash
# End-to-end Carryover demo: two agents, one Meko datapack, then an optional bench.
# Workspaces are created under out/ws/ and are gitignored.
#
#   bash demo/run_demo.sh
#   bash demo/run_demo.sh --fresh
#   bash demo/run_demo.sh --skip-agents
#   bash demo/run_demo.sh --bench
#
# Cursor (and any other cursor-agent run that uses MCP) needs --approve-mcps.
# Override AGENT_A_CMD / AGENT_B_CMD / AGENT_B_KIND / CURSOR_AGENT as needed.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

SKIP_AGENTS=0
RUN_BENCH=0
FRESH=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-agents) SKIP_AGENTS=1 ;;
    --bench) RUN_BENCH=1 ;;
    --fresh) FRESH=1 ;;
    *)
      echo "unknown flag: $1" >&2
      echo "usage: bash demo/run_demo.sh [--skip-agents] [--bench] [--fresh]" >&2
      exit 2
      ;;
  esac
  shift
done

CURSOR_AGENT="${CURSOR_AGENT:-cursor-agent}"
export CURSOR_AGENT
AGENT_A_ID="${AGENT_A_ID:-cursor-grok}"
AGENT_A_KIND="${AGENT_A_KIND:-cursor}"
AGENT_B_ID="${AGENT_B_ID:-claude-code}"
AGENT_B_KIND="${AGENT_B_KIND:-claude}"
if [[ -z "${AGENT_A_CMD:-}" ]]; then
  AGENT_A_CMD="\"\$CURSOR_AGENT\" -p \"\$(cat {prompt_file})\" --model grok-4.7-low-fast --output-format json --trust --approve-mcps --force"
fi
if [[ -z "${AGENT_B_CMD:-}" ]]; then
  AGENT_B_CMD="claude -p \"\$(cat {prompt_file})\" --output-format json --permission-mode acceptEdits --mcp-config .mcp.json"
fi
if [[ "$FRESH" -eq 1 ]]; then
  DATAPACK="carryover-demo-$(date +%Y%m%d%H%M%S)"
else
  DATAPACK="${DATAPACK:-carryover-demo}"
fi

OUT="$ROOT/out"
WS_A="$OUT/ws/session-a"
WS_B="$OUT/ws/session-b"
mkdir -p "$OUT"

banner() {
  printf '\n========== %s ==========\n' "$1"
}

run_agent() {
  local template="$1"
  local prompt_file="$2"
  local workdir="$3"
  local rendered="$template"
  local prompt_q work_q
  prompt_q="$(printf '%q' "$prompt_file")"
  work_q="$(printf '%q' "$workdir")"
  rendered="${rendered//\{prompt_file\}/$prompt_q}"
  rendered="${rendered//\{workdir\}/$work_q}"
  (
    cd "$workdir"
    eval "$rendered"
  )
}

copy_workspace() {
  local src="$1"
  local dest="$2"
  local strip="${3:-0}"
  rm -rf "$dest"
  mkdir -p "$dest"
  cp -a "$src"/. "$dest"/
  # A copied .git would make this directory look like a nested checkout of Carryover.
  find "$dest" -name .git -type d -prune -exec rm -rf {} +
  if [[ "$strip" -eq 1 ]]; then
    rm -rf "$dest/.cursor" "$dest/AGENTS.md" "$dest/CLAUDE.md" "$dest/.mcp.json"
  fi
}

# cursor-agent loads .cursor/mcp.json only when the workspace is its own git root.
# Commit the fixture first. connect writes .cursor/, AGENTS.md, CLAUDE.md, and
# .mcp.json afterwards, and those paths are excluded from this commit.
commit_workspace_start() {
  local dest="$1"
  (
    cd "$dest"
    unset GIT_DIR GIT_WORK_TREE
    git init -q
    mkdir -p .git/info
    printf '\n.cursor/\nAGENTS.md\nCLAUDE.md\n.mcp.json\n' >> .git/info/exclude
    git add -A
    git -c user.name=carryover -c user.email=carryover@example.invalid commit -q -m "workspace start"
  )
}

write_prompt() {
  local task="$1"
  local dest="$2"
  cp "$task" "$dest"
  printf '\nFollow the Carryover protocol in AGENTS.md or CLAUDE.md. Datapack: %s.\n' "$DATAPACK" >> "$dest"
}

check_repo() {
  local repo="$1"
  local dest="$2"
  local base="$3"
  local introduced total code1 code2
  set +e
  introduced="$(python3 -m carryover check "$repo" --changed-since "$base" --json)"
  code1=$?
  total="$(python3 -m carryover check "$repo" --json)"
  code2=$?
  set -e
  if [[ "$code1" -gt 1 || "$code2" -gt 1 ]]; then
    echo "checker failed on $repo" >&2
    exit 1
  fi
  python3 - "$dest" "$base" "$introduced" "$total" << 'PY'
import json
import sys

dest, base, introduced, total = sys.argv[1:5]
payload = {
    "introduced": json.loads(introduced),
    "total": json.loads(total),
    "changed_since": base,
}
with open(dest, "w", encoding="utf-8") as handle:
    json.dump(payload, handle, indent=2)
    handle.write("\n")
print(
    f"introduced {len(payload['introduced'])} violation(s); "
    f"total {len(payload['total'])}"
)
PY
  python3 -m carryover check "$repo" --changed-since "$base" || true
}

banner "Meko"
python3 - << 'PY'
import os
import socket
import urllib.parse

url = os.environ.get("MEKO_URL", "http://127.0.0.1:7777/mcp")
parsed = urllib.parse.urlparse(url)
host = parsed.hostname or "127.0.0.1"
port = parsed.port or (443 if parsed.scheme == "https" else 80)
socket.create_connection((host, port), 3).close()
print(f"Meko is reachable at {host}:{port}")
PY

if [[ "$SKIP_AGENTS" -eq 0 ]]; then
  banner "Init $DATAPACK"
  python3 -m carryover init --datapack "$DATAPACK"

  banner "Session 1 ($AGENT_A_ID)"
  copy_workspace "$ROOT/demo/warehouse" "$WS_A" 0
  commit_workspace_start "$WS_A"
  python3 -m carryover connect --agent "$AGENT_A_KIND" --repo "$WS_A" --datapack "$DATAPACK" --agent-id "$AGENT_A_ID"
  write_prompt "$ROOT/demo/tasks/session1.md" "$OUT/prompt-session1.md"
  run_agent "$AGENT_A_CMD" "$OUT/prompt-session1.md" "$WS_A" | tee "$OUT/session1-agent.json"

  banner "Check session 1"
  check_repo "$WS_A" "$OUT/check-session1.json" "$ROOT/demo/warehouse"

  banner "Session 2 ($AGENT_B_ID)"
  # Fresh copy of the pristine fixture. B must not see A's edited models.
  # The only path for A's lesson is the Meko datapack.
  copy_workspace "$ROOT/demo/warehouse" "$WS_B" 0
  commit_workspace_start "$WS_B"
  python3 -m carryover connect --agent "$AGENT_B_KIND" --repo "$WS_B" --datapack "$DATAPACK" --agent-id "$AGENT_B_ID"
  write_prompt "$ROOT/demo/tasks/session2.md" "$OUT/prompt-session2.md"
  run_agent "$AGENT_B_CMD" "$OUT/prompt-session2.md" "$WS_B" | tee "$OUT/session2-agent.json"

  banner "Check session 2"
  check_repo "$WS_B" "$OUT/check-session2.json" "$ROOT/demo/warehouse"
else
  banner "Skipping agents; reusing out/"
fi

banner "Trace"
python3 -m carryover trace --datapack "$DATAPACK" --out "$OUT/trace.md" --html "$OUT/trace.html"
echo
echo "Decision story (also in out/trace.md):"
awk '
  /^# Decision story/ { show=1; next }
  /^# / { show=0 }
  show { print }
' "$OUT/trace.md"

if [[ "$RUN_BENCH" -eq 1 ]]; then
  banner "Bench session 2 (none, stuffed, meko)"
  # Every arm starts from the pristine fixture, same as session B.
  python3 -m carryover bench \
    --task "$ROOT/demo/tasks/session2.md" \
    --base "$ROOT/demo/warehouse" \
    --agent-cmd "$AGENT_B_CMD" \
    --arms none,stuffed,meko \
    --datapack "$DATAPACK" \
    --agent "$AGENT_B_KIND" \
    --agent-id "$AGENT_B_ID" \
    --out "$OUT/bench.json"
fi

banner "Done"
echo "Datapack: $DATAPACK"
echo "Trace: $OUT/trace.md"
echo "HTML:  $OUT/trace.html"
