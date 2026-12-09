"""Seed a Meko datapack with the demo knowledge base and standards."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from carryover.meko import MekoError
from carryover.standards import Standard, load_standards

SEED_AGENT = "carryover-seed"
DESCRIPTION = (
    "Carryover team memory for warehouse standards, decision traces, "
    "and shared lessons across coding agents."
)
_RULE_PREFIX = re.compile(r"((?:ORG|LOB|PRJ)-[A-Z0-9]+-\d+)\b")


@dataclass(frozen=True)
class InitResult:
    datapack_name: str
    datapack_id: str
    created: bool
    uploaded: int
    skipped: int
    added: int
    promoted: int
    present: int

    def format_summary(self) -> str:
        state = "created" if self.created else "existing"
        return (
            f"datapack {self.datapack_name} ({self.datapack_id}) {state}\n"
            f"description updated\n"
            f"knowledge: uploaded={self.uploaded} skipped={self.skipped}\n"
            f"standards: added={self.added} promoted={self.promoted} already_present={self.present}\n"
        )


def default_demo() -> Path:
    candidates = [Path.cwd() / "demo", Path(__file__).resolve().parents[1] / "demo"]
    for demo in candidates:
        if (demo / "standards.json").is_file():
            return demo
    raise FileNotFoundError("demo/standards.json not found; run from the carryover repo")


def init_datapack(
    client: Any,
    datapack_name: str,
    demo: str | Path | None = None,
    *,
    poll_interval: float = 0.5,
    poll_timeout: float = 180.0,
) -> InitResult:
    root = Path(demo) if demo is not None else default_demo()
    standards = load_standards(root / "standards.json")
    knowledge = sorted((root / "knowledge").glob("*.md"))
    if not knowledge:
        raise FileNotFoundError(f"no markdown files in {root / 'knowledge'}")

    bootstrap = client.call(
        "conversation_create",
        agent_id=SEED_AGENT,
        title="carryover init",
        session_id=f"carryover-seed:bootstrap:{datapack_name}",
    )
    bootstrap_id = _conversation_id(bootstrap)
    listed = client.call(
        "datapack_list",
        conversation_id=bootstrap_id,
        query=datapack_name,
        limit=0,
    )
    datapack_id = _find_datapack(listed, datapack_name)
    created = datapack_id is None
    if datapack_id is None:
        created_payload = client.call(
            "datapack_create",
            name=datapack_name,
            conversation_id=bootstrap_id,
        )
        datapack_id = _datapack_id(created_payload)
    client.call(
        "datapack_update",
        datapack_id=datapack_id,
        conversation_id=bootstrap_id,
        description=DESCRIPTION,
    )
    seeded = client.call(
        "conversation_create",
        agent_id=SEED_AGENT,
        title="carryover seed",
        datapack_id=datapack_id,
        session_id=f"carryover-seed:{datapack_name}",
    )
    conversation_id = _conversation_id(seeded)

    uploaded = 0
    skipped = 0
    for path in knowledge:
        payload = client.call(
            "knowledgebase_upload_file",
            path=str(path.resolve()),
            conversation_id=conversation_id,
            datapack_id=datapack_id,
            agent_id=SEED_AGENT,
        )
        if not isinstance(payload, dict):
            raise MekoError(f"unexpected upload response for {path.name}")
        state = _doc_state(payload)
        document_key = payload.get("document_key") or payload.get("key")
        if document_key and state != "completed":
            state = _poll_document(
                client,
                document_key=str(document_key),
                conversation_id=conversation_id,
                datapack_id=datapack_id,
                state=state,
                filename=path.name,
                poll_interval=poll_interval,
                poll_timeout=poll_timeout,
            )
        elif document_key:
            confirmed = client.call(
                "knowledgebase_document_status",
                document_key=str(document_key),
                conversation_id=conversation_id,
                datapack_id=datapack_id,
                agent_id=SEED_AGENT,
            )
            state = _doc_state(confirmed if isinstance(confirmed, dict) else payload)
        if state == "failed":
            raise MekoError(f"knowledge indexing failed for {path.name}")
        if payload.get("already_uploaded"):
            skipped += 1
            disposition = "skipped"
        else:
            uploaded += 1
            disposition = "uploaded"
        print(f"knowledge {path.name}: {disposition} ({state or 'unknown'})", flush=True)

    existing = _existing_standards(client, conversation_id, datapack_id)
    added = 0
    promoted = 0
    present = 0
    for rule in standards:
        current = existing.get(rule.id)
        if current and current["promoted"]:
            present += 1
            continue
        if current:
            _promote(client, conversation_id, datapack_id, current["id"])
            promoted += 1
            continue
        memory_id = _add_standard(client, conversation_id, datapack_id, rule)
        _promote(client, conversation_id, datapack_id, memory_id)
        added += 1
        promoted += 1

    result = InitResult(
        datapack_name=datapack_name,
        datapack_id=datapack_id,
        created=created,
        uploaded=uploaded,
        skipped=skipped,
        added=added,
        promoted=promoted,
        present=present,
    )
    print(result.format_summary(), end="", flush=True)
    return result


def _poll_document(
    client: Any,
    *,
    document_key: str,
    conversation_id: str,
    datapack_id: str,
    state: str,
    filename: str,
    poll_interval: float,
    poll_timeout: float,
) -> str:
    deadline = time.time() + poll_timeout
    while state not in {"completed", "failed"}:
        status = client.call(
            "knowledgebase_document_status",
            document_key=document_key,
            conversation_id=conversation_id,
            datapack_id=datapack_id,
            agent_id=SEED_AGENT,
        )
        state = _doc_state(status if isinstance(status, dict) else {})
        if state in {"completed", "failed"}:
            break
        if time.time() > deadline:
            raise MekoError(f"timed out indexing {filename}")
        if poll_interval:
            time.sleep(poll_interval)
    return state


def _existing_standards(client: Any, conversation_id: str, datapack_id: str) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for promoted in (True, False):
        payload = client.call(
            "memory_get_all",
            conversation_id=conversation_id,
            datapack_id=datapack_id,
            agent_id=SEED_AGENT,
            promoted=promoted,
        )
        for row in _memory_rows(payload, promoted):
            rule_id = _memory_rule_id(row)
            memory_id = _memory_id(row)
            if not rule_id or not memory_id or rule_id in found:
                continue
            found[rule_id] = {"id": memory_id, "promoted": promoted}
    return found


def _add_standard(client: Any, conversation_id: str, datapack_id: str, rule: Standard) -> str:
    text = f"{rule.id}: {rule.title}. {rule.text}"
    payload = client.call(
        "memory_add",
        text=text,
        conversation_id=conversation_id,
        datapack_id=datapack_id,
        agent_id=SEED_AGENT,
        metadata=json.dumps({"kind": "standard", "layer": rule.layer, "rule_id": rule.id}),
    )
    return _new_memory_id(payload)


def _promote(client: Any, conversation_id: str, datapack_id: str, memory_id: str) -> None:
    payload = client.call(
        "memory_promote",
        conversation_id=conversation_id,
        datapack_id=datapack_id,
        agent_id=SEED_AGENT,
        memory_ids=[memory_id],
    )
    missing = []
    if isinstance(payload, dict):
        missing = payload.get("not_found_ids") or []
    if missing:
        raise MekoError(f"memory_promote did not find {missing}")


def _doc_state(payload: dict[str, Any]) -> str:
    state = str(payload.get("state") or "").lower()
    if state:
        return state
    document = payload.get("document") if isinstance(payload.get("document"), dict) else {}
    status = str(document.get("status") or payload.get("document_status") or "").lower()
    if status == "completed":
        return "completed"
    if status == "failed":
        return "failed"
    if status in {"queued", "processing"}:
        return "indexing"
    return status


def _conversation_id(payload: Any) -> str:
    if isinstance(payload, dict):
        for key in ("id", "conversation_id"):
            if payload.get(key):
                return str(payload[key])
    raise MekoError(f"conversation_create returned no id: {payload!r}"[:400])


def _datapack_id(payload: Any) -> str:
    if isinstance(payload, dict):
        for key in ("datapack_id", "id"):
            if payload.get(key):
                return str(payload[key])
        inner = payload.get("datapack")
        if isinstance(inner, dict):
            for key in ("datapack_id", "id"):
                if inner.get(key):
                    return str(inner[key])
    raise MekoError(f"datapack_create returned no id: {payload!r}"[:400])


def _find_datapack(payload: Any, name: str) -> str | None:
    rows: list[Any]
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = []
        for key in ("datapacks", "results", "items"):
            if isinstance(payload.get(key), list):
                rows = payload[key]
                break
    else:
        rows = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        row_name = row.get("datapack_name") or row.get("name")
        if row_name == name:
            found = row.get("datapack_id") or row.get("id")
            if found:
                return str(found)
    return None


def _memory_rows(payload: Any, promoted: bool) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    keys = ("promoted_memories", "memories", "results") if promoted else ("memories", "results")
    for key in keys:
        rows = payload.get(key)
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]
    return []


def _memory_rule_id(row: dict[str, Any]) -> str | None:
    metadata = row.get("metadata")
    if isinstance(metadata, str):
        import json

        try:
            metadata = json.loads(metadata)
        except json.JSONDecodeError:
            metadata = None
    if isinstance(metadata, dict) and metadata.get("rule_id"):
        return str(metadata["rule_id"])
    for key in ("data", "memory", "text"):
        value = row.get(key)
        if isinstance(value, str):
            match = _RULE_PREFIX.match(value.strip())
            if match:
                return match.group(1)
    return None


def _memory_id(row: dict[str, Any]) -> str | None:
    for key in ("id", "memory_id"):
        if row.get(key):
            return str(row[key])
    return None


def _new_memory_id(payload: Any) -> str:
    if isinstance(payload, dict):
        if payload.get("id") or payload.get("memory_id"):
            return str(payload.get("id") or payload.get("memory_id"))
        for key in ("results", "memories"):
            rows = payload.get(key)
            if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                found = rows[0].get("id") or rows[0].get("memory_id")
                if found:
                    return str(found)
    raise MekoError(f"memory_add returned no id: {payload!r}"[:400])
