"""Write per-agent Meko MCP config and the Carryover protocol into a repo."""

from __future__ import annotations

import json
import os
from pathlib import Path

from carryover.meko import DEFAULT_URL, MekoError, USER_AGENT

AGENTS = ("cursor", "claude", "codex")


def load_protocol_template() -> str:
    path = Path(__file__).resolve().parent / "templates" / "protocol.md"
    return path.read_text(encoding="utf-8")


def render_protocol(datapack: str, agent_id: str) -> str:
    return load_protocol_template().format(datapack=datapack, agent_id=agent_id)


def connect(
    agent: str,
    repo: str | Path,
    datapack: str,
    agent_id: str | None = None,
    meko_url: str | None = None,
) -> str:
    if agent not in AGENTS:
        raise MekoError(f"unknown agent {agent!r}; expected one of {', '.join(AGENTS)}")
    root = Path(repo)
    if not root.is_dir():
        raise FileNotFoundError(f"repo not found: {root}")
    chosen_id = agent_id or agent
    url = meko_url or os.environ.get("MEKO_URL") or DEFAULT_URL
    lines: list[str] = []
    if agent == "cursor":
        path = root / ".cursor" / "mcp.json"
        _write_mcp(path, {"url": url, "headers": _headers("${env:MEKO_TOKEN}")})
        lines.append(f"wrote {path}")
    elif agent == "claude":
        path = root / ".mcp.json"
        _write_mcp(
            path,
            {"type": "http", "url": url, "headers": _headers("${MEKO_TOKEN}")},
        )
        lines.append(f"wrote {path}")
    protocol_name = "CLAUDE.md" if agent == "claude" else "AGENTS.md"
    protocol_path = root / protocol_name
    protocol_path.write_text(render_protocol(datapack, chosen_id), encoding="utf-8")
    lines.append(f"wrote {protocol_path}")
    if agent == "codex":
        lines.append("Add this to ~/.codex/config.toml (not written automatically):")
        lines.append(_codex_toml(url))
    return "\n".join(lines) + "\n"


def _headers(authorization: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {authorization}", "User-Agent": USER_AGENT}


def _write_mcp(path: Path, server: dict) -> None:
    data: dict = {"mcpServers": {}}
    if path.exists():
        try:
            current = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise MekoError(f"{path} is not valid JSON: {exc}") from exc
        if isinstance(current, dict) and isinstance(current.get("mcpServers"), dict):
            data = current
            data.setdefault("mcpServers", {})
    data["mcpServers"]["meko"] = server
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _codex_toml(url: str) -> str:
    return (
        "[mcp_servers.meko]\n"
        f'url = "{url}"\n'
        'http_headers = { Authorization = "Bearer ${MEKO_TOKEN}", "User-Agent" = "carryover/0.1" }\n'
    )
