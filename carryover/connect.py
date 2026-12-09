"""Write per-agent Meko MCP config and the Carryover protocol into a repo."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from carryover.meko import DEFAULT_URL, MekoError, USER_AGENT
from carryover.seed import _find_datapack

AGENTS = ("cursor", "claude", "codex")


def load_protocol_template() -> str:
    path = Path(__file__).resolve().parent / "templates" / "protocol.md"
    return path.read_text(encoding="utf-8")


def render_protocol(datapack: str, datapack_id: str, agent_id: str) -> str:
    return load_protocol_template().format(
        datapack=datapack,
        datapack_id=datapack_id,
        agent_id=agent_id,
    )


def resolve_datapack_id(client: Any, name: str) -> str:
    """Resolve a datapack name to its UUID via datapack_list, then datapack_search."""
    bootstrap = client.call(
        "conversation_create",
        agent_id="carryover-connect",
        title="carryover connect lookup",
        session_id=f"carryover-connect:{name}",
    )
    conversation_id = _conversation_id(bootstrap)
    listed = client.call(
        "datapack_list",
        conversation_id=conversation_id,
        query=name,
        limit=0,
    )
    found = _find_datapack(listed, name)
    if not found:
        searched = _search_datapacks(client, conversation_id, name)
        if searched is not None:
            found = _find_datapack(searched, name)
    if not found:
        raise MekoError(f"datapack {name} not found; run init first")
    return found


def connect(
    agent: str,
    repo: str | Path,
    datapack: str,
    agent_id: str | None = None,
    meko_url: str | None = None,
    client: Any | None = None,
) -> str:
    if agent not in AGENTS:
        raise MekoError(f"unknown agent {agent!r}; expected one of {', '.join(AGENTS)}")
    root = Path(repo)
    if not root.is_dir():
        raise FileNotFoundError(f"repo not found: {root}")
    chosen_id = agent_id or agent
    url = meko_url or os.environ.get("MEKO_URL") or DEFAULT_URL
    if client is None:
        from carryover.meko import MekoClient

        client = MekoClient()
    datapack_id = resolve_datapack_id(client, datapack)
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
    protocol_path.write_text(
        render_protocol(datapack, datapack_id, chosen_id),
        encoding="utf-8",
    )
    lines.append(f"wrote {protocol_path}")
    lines.append(f"datapack_id: {datapack_id}")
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


def _conversation_id(payload: Any) -> str:
    if isinstance(payload, dict):
        for key in ("id", "conversation_id"):
            if payload.get(key):
                return str(payload[key])
    raise MekoError("conversation_create returned no id")


def _search_datapacks(client: Any, conversation_id: str, name: str) -> Any:
    try:
        return client.call(
            "datapack_search",
            conversation_id=conversation_id,
            query=name,
        )
    except MekoError:
        return None


def _codex_toml(url: str) -> str:
    return (
        "[mcp_servers.meko]\n"
        f'url = "{url}"\n'
        'http_headers = { Authorization = "Bearer ${MEKO_TOKEN}", "User-Agent" = "carryover/0.1" }\n'
    )
