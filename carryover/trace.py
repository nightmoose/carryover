"""Decision story and audit report from a Meko datapack.

Shapes below were probed against local Meko 1.20261207.0 (datapack carryover-probe2,
deleted after the probe):

- conversation_list returns conversations most-recently-updated first. Each row has
  id, agent_id, title, metadata, created_at, updated_at, message_count.
- conversation_get with include_messages returns those fields plus messages, oldest
  first. A message has message_id, input, output, reasoning, plan, metadata, created_at.
  metadata keeps kind, files, and rule_ids.
- memory_get_all returns memories or promoted_memories (20 newest) plus total.
  A row has id, data, agent_id, conversation_id, created_at. Promoted rows add
  promoted_to_kb_at and omit metadata. Private rows also omit metadata.
- memory_get_by_id returns metadata for a private memory and errors once the memory
  is promoted. Rule ids are therefore also read from the memory text and from the
  decision messages in the memory's conversation.
- datapack_metrics returns context_size (tokens, knowledge, memories, conversations),
  context_efficiency, context_relevance, and searches.
- artifact_put returns content_hash.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from carryover.meko import MekoError, fetch_call_log
from carryover.seed import _find_datapack
from carryover.standards import load_standards

_SEARCH_TOOLS = {"context_search", "memory_search", "knowledgebase_search"}
_MEMORY_STEPS = {"memory_search", "context_search"}
_KB_STEPS = {"knowledge_base_search", "knowledgebase_search"}
_KB_BUCKETS = {"knowledge_base", "knowledgebase", "documents", "chunks", "hits"}

_UUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_RULE = re.compile(r"\b((?:ORG|LOB|PRJ)-[A-Z0-9]+-\d+)\b")
_TRACE_AGENT = "carryover-trace"
_STORY_LIMIT = 10


@dataclass
class DecisionCard:
    message_id: str
    agent_id: str
    session_title: str
    conversation_id: str
    asked: str
    decision: str
    why: str
    plan: list[str]
    files: list[str]
    rules: list[str]
    evidence: list[str]
    provenance: list[str]
    searches: list[str]


@dataclass
class SessionView:
    conversation_id: str
    agent_id: str
    title: str
    created_at: str
    searches: list[str]
    cards: list[DecisionCard]
    check_line: str = ""


@dataclass
class CheckView:
    introduced: list[Any] | None
    total: list[Any] | None


@dataclass
class Report:
    datapack_name: str
    story: list[str]
    sessions: list[SessionView]
    audit_lines: list[str]
    cards_by_id: dict[str, DecisionCard] = field(default_factory=dict)
    memories_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    markdown: str = ""
    html: str = ""


def render_trace(
    *,
    datapack_name: str,
    conversations: list[dict[str, Any]],
    memories: list[dict[str, Any]],
    metrics: dict[str, Any] | None,
    check_before: Any = None,
    check_after: Any = None,
    standard_ids: set[str],
    calls: list[dict[str, Any]] | None = None,
    datapack_id: str = "",
    call_log_available: bool = True,
) -> Report:
    conversations = [row for row in conversations if isinstance(row, dict)]
    memories = [row for row in memories if isinstance(row, dict)]
    by_convo = {str(row.get("id")): row for row in conversations if row.get("id")}
    novel_by_convo = {
        convo_id: _novel_rules(row, standard_ids) for convo_id, row in by_convo.items()
    }
    memory_index = {str(row.get("id")): row for row in memories if row.get("id")}
    sessions = [_session_view(row) for row in _session_rows(conversations)]
    session_ids = {session.conversation_id for session in sessions}
    before = _normalize_check(check_before)
    after = _normalize_check(check_after)
    cards: list[DecisionCard] = []
    prior: set[str] = set()
    for session in sessions:
        convo = by_convo[session.conversation_id]
        for message in _messages(convo):
            if not _is_decision(message):
                continue
            card = _card(
                session,
                message,
                memory_index,
                by_convo,
                novel_by_convo,
                standard_ids,
                prior,
                session_ids,
                calls or [],
                datapack_id,
                call_log_available=call_log_available,
            )
            session.cards.append(card)
            cards.append(card)
        if call_log_available:
            session.searches = _call_search_lines(calls or [], session.conversation_id, datapack_id)
        else:
            session.searches = ["Call log unavailable."]
        prior.add(session.conversation_id)
    _assign_checks(sessions, before, after)
    story = _story(sessions, memories, by_convo, novel_by_convo, standard_ids, before, after)
    audit = _audit(
        sessions,
        cards,
        memories,
        metrics,
        before,
        after,
        call_count=sum(
            len(_matching_calls(calls or [], session.conversation_id, datapack_id))
            for session in sessions
        ),
        call_log_available=call_log_available,
    )
    report = Report(
        datapack_name=datapack_name,
        story=story,
        sessions=sessions,
        audit_lines=audit,
        cards_by_id={card.message_id: card for card in cards if card.message_id},
        memories_by_id=memory_index,
    )
    report.markdown = _markdown(report)
    report.html = _html(report)
    return report


def explain_text(report: Report, target_id: str) -> str | None:
    card = report.cards_by_id.get(target_id)
    if card is not None:
        return _explain_decision(card)
    memory = report.memories_by_id.get(target_id)
    if memory is None:
        folded = {key.lower(): key for key in report.cards_by_id}
        folded.update({key.lower(): key for key in report.memories_by_id})
        canonical = folded.get(target_id.lower())
        if canonical in report.cards_by_id:
            return _explain_decision(report.cards_by_id[canonical])
        if canonical in report.memories_by_id:
            memory = report.memories_by_id[canonical]
    if memory is None:
        return None
    return _explain_memory(report, memory)


def trace_datapack(
    client: Any,
    datapack_name: str,
    *,
    out: str | Path | None = None,
    html_out: str | Path | None = None,
    results_dir: str | Path | None = None,
    demo: str | Path | None = None,
) -> tuple[Report, str]:
    report, content_hash = _collect_and_render(
        client,
        datapack_name,
        results_dir=results_dir,
        demo=demo,
        out=out,
    )
    markdown = report.markdown
    if out is not None:
        dest = Path(out)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(markdown, encoding="utf-8")
        html_path = Path(html_out) if html_out is not None else dest.with_suffix(".html")
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(report.html, encoding="utf-8")
    elif html_out is not None:
        html_path = Path(html_out)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(report.html, encoding="utf-8")
    return report, content_hash


def explain_datapack(client: Any, datapack_name: str, target_id: str, *, demo: str | Path | None = None) -> str:
    report, _hash = _collect_and_render(client, datapack_name, demo=demo, store_artifact=False)
    text = explain_text(report, target_id)
    if text is None:
        raise MekoError(f"no decision or lesson found for {target_id}")
    return text


def _collect_and_render(
    client: Any,
    datapack_name: str,
    *,
    results_dir: str | Path | None = None,
    demo: str | Path | None = None,
    out: str | Path | None = None,
    store_artifact: bool = True,
) -> tuple[Report, str]:
    datapack_id, conversations, memories, metrics, artifact_conversation = _load(
        client, datapack_name
    )
    standard_ids = _standard_ids(demo)
    directory = Path(results_dir) if results_dir is not None else (Path(out).parent if out else Path("out"))
    before, after = _load_checks(directory)
    call_rows, call_log_available = _load_call_log(client)
    session_ids = {str(row.get("id") or "") for row in _session_rows(conversations)}
    filtered_calls = _filter_calls(call_rows or [], session_ids, datapack_id)
    if out is not None or results_dir is not None or store_artifact:
        directory.mkdir(parents=True, exist_ok=True)
        blob = json.dumps(filtered_calls, indent=2) + "\n"
        token = getattr(client, "token", None)
        from carryover.meko import _redact

        (directory / "calls.json").write_text(_redact(blob, token), encoding="utf-8")
    report = render_trace(
        datapack_name=datapack_name,
        conversations=conversations,
        memories=memories,
        metrics=metrics if isinstance(metrics, dict) else {},
        check_before=before,
        check_after=after,
        standard_ids=standard_ids,
        calls=filtered_calls,
        datapack_id=datapack_id,
        call_log_available=call_log_available,
    )
    content_hash = ""
    if store_artifact:
        content_hash = _store_artifact(
            client,
            datapack_id=datapack_id,
            conversation_id=artifact_conversation,
            markdown=report.markdown,
        )
    return report, content_hash


def _load(client: Any, datapack_name: str) -> tuple[str, list[dict], list[dict], Any, str]:
    bootstrap = client.call(
        "conversation_create",
        agent_id=_TRACE_AGENT,
        title="carryover trace lookup",
        session_id=f"carryover-trace:lookup:{datapack_name}",
    )
    bootstrap_id = _conversation_id(bootstrap)
    listed = client.call(
        "datapack_list",
        conversation_id=bootstrap_id,
        query=datapack_name,
        limit=0,
    )
    datapack_id = _find_datapack(listed, datapack_name)
    if not datapack_id:
        raise MekoError(f"datapack {datapack_name} not found")
    conversations = _list_conversations(client, datapack_id, bootstrap_id)
    detailed: list[dict[str, Any]] = []
    for row in conversations:
        detailed.append(_conversation_with_messages(client, row, datapack_id))
    holder = client.call(
        "conversation_create",
        agent_id=_TRACE_AGENT,
        title="carryover trace",
        datapack_id=datapack_id,
        session_id=f"carryover-trace:{datapack_id}",
    )
    holder_id = _conversation_id(holder)
    memories = _all_memories(client, holder_id, datapack_id)
    memories = [_hydrate_memory(client, holder_id, datapack_id, row) for row in memories]
    try:
        metrics = client.call(
            "datapack_metrics",
            conversation_id=holder_id,
            datapack_id=datapack_id,
        )
    except MekoError:
        metrics = {}
    return datapack_id, detailed, memories, metrics, holder_id


def _list_conversations(client: Any, datapack_id: str, conversation_id: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    for _page in range(20):
        payload = client.call(
            "conversation_list",
            datapack_id=datapack_id,
            conversation_id=conversation_id,
            limit=100,
            offset=offset,
        )
        batch = _rows(payload, "conversations")
        rows.extend(batch)
        has_more = bool(payload.get("has_more")) if isinstance(payload, dict) else False
        if not batch or not has_more:
            break
        offset += len(batch)
    return rows


def _conversation_with_messages(client: Any, row: dict[str, Any], datapack_id: str) -> dict[str, Any]:
    convo_id = str(row.get("id") or row.get("conversation_id") or "")
    agent_id = str(row.get("agent_id") or "")
    messages: list[dict[str, Any]] = []
    seen: set[str] = set()
    offset = 0
    merged = dict(row)
    for _page in range(20):
        payload = client.call(
            "conversation_get",
            conversation_id=convo_id,
            include_messages=True,
            agent_id=agent_id or None,
            datapack_id=datapack_id,
            limit=100,
            offset=offset,
        )
        if isinstance(payload, dict):
            merged.update({key: value for key, value in payload.items() if key != "messages"})
            batch = payload.get("messages") if isinstance(payload.get("messages"), list) else []
            total = int(payload.get("message_count") or 0)
        else:
            batch = []
            total = 0
        fresh = []
        for message in batch:
            if not isinstance(message, dict):
                continue
            marker = str(message.get("message_id") or message.get("id") or len(seen))
            if marker in seen:
                continue
            seen.add(marker)
            fresh.append(message)
        messages.extend(fresh)
        if not fresh or (total and len(messages) >= total) or len(batch) < 100:
            break
        offset += len(batch)
    merged["messages"] = messages
    merged["id"] = convo_id
    return merged


def _all_memories(client: Any, conversation_id: str, datapack_id: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for promoted in (False, True):
        payload = client.call(
            "memory_get_all",
            conversation_id=conversation_id,
            datapack_id=datapack_id,
            promoted=promoted,
        )
        key = "promoted_memories" if promoted else "memories"
        for row in _rows(payload, key):
            memory_id = str(row.get("id") or "")
            if not memory_id or memory_id in seen:
                continue
            seen.add(memory_id)
            item = dict(row)
            item["promoted"] = promoted or bool(row.get("promoted_to_kb_at"))
            found.append(item)
    return found


def _hydrate_memory(client: Any, conversation_id: str, datapack_id: str, row: dict[str, Any]) -> dict[str, Any]:
    if _meta(row.get("metadata")):
        return row
    memory_id = str(row.get("id") or "")
    if not memory_id:
        return row
    try:
        full = client.call(
            "memory_get_by_id",
            memory_id=memory_id,
            conversation_id=conversation_id,
            datapack_id=datapack_id,
            agent_id=row.get("agent_id") or None,
        )
    except MekoError:
        return row
    if not isinstance(full, dict):
        return row
    merged = dict(row)
    if full.get("metadata"):
        merged["metadata"] = full["metadata"]
    for key in ("memory", "data"):
        if full.get(key) and not merged.get("data"):
            merged["data"] = full[key]
    return merged


def _store_artifact(client: Any, *, datapack_id: str, conversation_id: str, markdown: str) -> str:
    raw = markdown.encode("utf-8")
    local_hash = hashlib.sha256(raw).hexdigest()
    payload = client.call(
        "artifact_put",
        filename="trace.md",
        content_base64=base64.b64encode(raw).decode("ascii"),
        content_type="text/markdown",
        conversation_id=conversation_id,
        datapack_id=datapack_id,
        agent_id=_TRACE_AGENT,
    )
    remote = ""
    if isinstance(payload, dict):
        remote = str(payload.get("content_hash") or "")
    return remote or local_hash


def _standard_ids(demo: str | Path | None) -> set[str]:
    if demo is None:
        from carryover.seed import default_demo

        root = default_demo()
    else:
        root = Path(demo)
    path = root / "standards.json"
    if not path.is_file():
        return set()
    return {item.id for item in load_standards(path)}


def _load_checks(directory: Path) -> tuple[list[Any] | None, list[Any] | None]:
    return _read_check(directory / "check-session1.json"), _read_check(directory / "check-session2.json")


def _read_check(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if isinstance(payload, dict) and ("introduced" in payload or "total" in payload):
        return payload
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("violations"), list):
        return payload["violations"]
    return None


def _normalize_check(value: Any) -> CheckView | None:
    if value is None:
        return None
    if isinstance(value, CheckView):
        return value
    if isinstance(value, dict) and ("introduced" in value or "total" in value or "violations" in value):
        introduced = value.get("introduced")
        total = value.get("total")
        if not isinstance(total, list) and isinstance(value.get("violations"), list):
            total = value["violations"]
        return CheckView(
            introduced=introduced if isinstance(introduced, list) else None,
            total=total if isinstance(total, list) else None,
        )
    if isinstance(value, list):
        # Older check files are the workspace total, not the introduced subset.
        return CheckView(introduced=None, total=value)
    return None


def _assign_checks(sessions: list[SessionView], before: CheckView | None, after: CheckView | None) -> None:
    """Attach workspace checks to sessions that logged a decision, in time order."""
    targets = [session for session in sessions if session.cards] or list(sessions)
    for session, snap in zip(targets, (before, after)):
        session.check_line = _session_check_line(snap)
    for session in sessions:
        if not session.check_line:
            session.check_line = _session_check_line(None)


def _load_call_log(client: Any) -> tuple[list[dict[str, Any]] | None, bool]:
    url = getattr(client, "url", None)
    token = getattr(client, "token", None)
    if not url or not token:
        return None, False
    rows = fetch_call_log(str(url), str(token))
    if rows is None:
        return None, False
    return rows, True


def _filter_calls(
    calls: list[dict[str, Any]],
    conversation_ids: set[str],
    datapack_id: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for conversation_id in conversation_ids:
        for row in _matching_calls(calls, conversation_id, datapack_id):
            marker = str(row.get("id"))
            if marker in seen:
                continue
            seen.add(marker)
            rows.append(row)
    rows.sort(key=lambda row: (str(row.get("at") or ""), _as_int(row.get("id"))))
    return rows


def _session_rows(conversations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for row in conversations:
        agent = str(row.get("agent_id") or "")
        title = str(row.get("title") or "")
        if agent.startswith("carryover-") or title.lower().startswith("carryover "):
            continue
        rows.append(row)
    rows.sort(key=lambda row: (str(row.get("created_at") or ""), str(row.get("id") or "")))
    return rows


def _session_view(row: dict[str, Any]) -> SessionView:
    return SessionView(
        conversation_id=str(row.get("id") or ""),
        agent_id=str(row.get("agent_id") or "unknown agent"),
        title=str(row.get("title") or "untitled session"),
        created_at=str(row.get("created_at") or ""),
        searches=[],
        cards=[],
    )


def _messages(convo: dict[str, Any]) -> list[dict[str, Any]]:
    messages = convo.get("messages")
    if not isinstance(messages, list):
        return []
    return [message for message in messages if isinstance(message, dict)]


def _is_decision(message: dict[str, Any]) -> bool:
    meta = _meta(message.get("metadata"))
    if meta.get("kind") == "decision":
        return True
    return bool(message.get("reasoning") or message.get("plan") or meta.get("rule_ids"))


def _card(
    session: SessionView,
    message: dict[str, Any],
    memories: dict[str, dict[str, Any]],
    conversations: dict[str, dict[str, Any]],
    novel_by_convo: dict[str, set[str]],
    standard_ids: set[str],
    prior_conversations: set[str],
    session_ids: set[str],
    calls: list[dict[str, Any]],
    datapack_id: str,
    call_log_available: bool = True,
) -> DecisionCard:
    meta = _meta(message.get("metadata"))
    rules = _unique(_meta_rules(meta) + _rule_ids_in_text(_blob(message)))
    evidence: list[str] = []
    provenance: list[str] = []
    linked: set[str] = set()
    retrieved = _session_retrieved_memories(calls, session.conversation_id, datapack_id)
    documents = _index_call_documents(calls, session.conversation_id, datapack_id)
    for memory_id in _cited_ids(message, set(memories), documents):
        memory = _memory_by_id(memories, memory_id)
        aliases: list[str] = []
        if memory is None:
            memory = _lesson_from_document(memory_id, documents, memories, standard_ids)
            if memory is not None:
                aliases = [memory_id]
        if memory is None:
            evidence.append(_document_evidence(memory_id, documents))
            continue
        real_id = str(memory.get("id") or memory_id)
        if real_id in linked:
            continue
        linked.add(real_id)
        evidence.append(_evidence_line(memory, conversations))
        if _worth_provenance(memory, standard_ids):
            line = _honest_provenance(
                memory,
                session,
                conversations,
                message,
                novel_by_convo,
                standard_ids,
                retrieved,
                call_log_available=call_log_available,
                alias_ids=aliases,
            )
            if line:
                provenance.append(line)
    for memory_id, memory in memories.items():
        if memory_id in linked:
            continue
        if not _rule_match(rules, memory, novel_by_convo, standard_ids):
            continue
        origin = str(memory.get("conversation_id") or "")
        if origin == session.conversation_id:
            continue
        if origin in session_ids and origin not in prior_conversations:
            continue
        evidence.append(_evidence_line(memory, conversations))
        line = _honest_provenance(
            memory,
            session,
            conversations,
            message,
            novel_by_convo,
            standard_ids,
            retrieved,
            call_log_available=call_log_available,
        )
        if line:
            provenance.append(line)
        linked.add(memory_id)
    return DecisionCard(
        message_id=str(message.get("message_id") or message.get("id") or ""),
        agent_id=session.agent_id,
        session_title=session.title,
        conversation_id=session.conversation_id,
        asked=_clean(message.get("input")),
        decision=_clean(message.get("output")),
        why=_clean(message.get("reasoning")),
        plan=_plan(message.get("plan")),
        files=_string_list(meta.get("files")),
        rules=rules,
        evidence=_unique(evidence),
        provenance=_unique(provenance),
        searches=_searches(message),
    )


def _worth_provenance(memory: dict[str, Any], standard_ids: set[str]) -> bool:
    agent = str(memory.get("agent_id") or "")
    if agent.startswith("carryover-"):
        return False
    meta = _meta(memory.get("metadata"))
    if meta.get("kind") == "learning" or _is_team_lesson(memory):
        return True
    rules = set(_meta_rules(meta) + _rule_ids_in_text(_memory_text(memory)))
    if any(rule not in standard_ids for rule in rules):
        return True
    return not rules


def _rule_match(
    decision_rules: list[str],
    memory: dict[str, Any],
    novel_by_convo: dict[str, set[str]],
    standard_ids: set[str],
) -> bool:
    """Match a later decision to a learning, including rule ids that survived only on the learning session's messages."""
    if not decision_rules:
        return False
    meta = _meta(memory.get("metadata"))
    rules = _effective_rules(memory, novel_by_convo, standard_ids)
    novel = {rule for rule in rules if rule not in standard_ids}
    if meta.get("kind") == "learning":
        target = rules
    elif _is_team_lesson(memory):
        target = novel or rules
    elif novel:
        target = novel
    else:
        return False
    return bool(set(decision_rules) & target)


def _effective_rules(
    memory: dict[str, Any],
    novel_by_convo: dict[str, set[str]],
    standard_ids: set[str],
) -> set[str]:
    meta = _meta(memory.get("metadata"))
    rules = set(_meta_rules(meta) + _rule_ids_in_text(_memory_text(memory)))
    kind = str(meta.get("kind") or "")
    pure_standard = (
        bool(rules) and rules <= standard_ids and kind != "learning" and not _is_team_lesson(memory)
    )
    if not pure_standard:
        rules |= novel_by_convo.get(str(memory.get("conversation_id") or ""), set())
    if kind == "learning":
        rules |= set(_meta_rules(meta))
    return rules


def _novel_rules(convo: dict[str, Any], standard_ids: set[str]) -> set[str]:
    found: set[str] = set()
    for message in _messages(convo):
        meta = _meta(message.get("metadata"))
        found.update(_meta_rules(meta))
        found.update(_rule_ids_in_text(_blob(message)))
    return {rule for rule in found if rule not in standard_ids}


def _cited_ids(
    message: dict[str, Any],
    known: set[str],
    documents: dict[str, dict[str, str]] | None = None,
) -> list[str]:
    meta = _meta(message.get("metadata"))
    found: list[str] = []
    for key in ("memory_id", "memory_ids", "retrieved_memory_ids", "evidence_ids"):
        found.extend(_string_list(meta.get(key)))
    for key in ("retrieved", "retrievals", "context", "searches"):
        found.extend(_ids_in_retrieved(meta.get(key)))
    text = " ".join(_clean(message.get(key)) for key in ("reasoning", "output", "input"))
    known_folded = {item.lower(): item for item in known}
    documents = documents or {}
    for match in _UUID.findall(text):
        canonical = known_folded.get(match.lower())
        if canonical:
            found.append(canonical)
            continue
        doc = documents.get(match.lower())
        if doc and doc.get("id"):
            found.append(doc["id"])
    return _unique(found)


def _ids_in_retrieved(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, str):
        found.extend(_UUID.findall(value))
    elif isinstance(value, dict):
        for key in ("memory_id", "id"):
            if value.get(key):
                found.append(str(value[key]))
        for key in ("memories", "results", "hits"):
            found.extend(_ids_in_retrieved(value.get(key)))
    elif isinstance(value, list):
        for item in value:
            found.extend(_ids_in_retrieved(item))
    return found


def _searches(message: dict[str, Any]) -> list[str]:
    meta = _meta(message.get("metadata"))
    found: list[str] = []
    for key in ("searches", "queries", "retrievals"):
        found.extend(_search_labels(meta.get(key)))
    if meta.get("kind") == "search" and meta.get("query"):
        found.append(str(meta["query"]))
    return _unique(item for item in found if item)


def _search_labels(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value.strip()] if value.strip() and not _UUID.fullmatch(value.strip()) else []
    if isinstance(value, dict):
        for key in ("query", "q", "text"):
            if value.get(key):
                return [str(value[key])]
        return []
    if isinstance(value, list):
        labels: list[str] = []
        for item in value:
            labels.extend(_search_labels(item))
        return labels
    return []


def _is_team_lesson(memory: dict[str, Any]) -> bool:
    return _memory_text(memory).lstrip().startswith("TEAM LESSON")


def _is_learning_memory(memory: dict[str, Any], standard_ids: set[str]) -> bool:
    agent = str(memory.get("agent_id") or "")
    if agent.startswith("carryover-"):
        return False
    if _is_team_lesson(memory) or _meta(memory.get("metadata")).get("kind") == "learning":
        return True
    rules = set(_rule_ids_in_text(_memory_text(memory)))
    return any(rule not in standard_ids for rule in rules)


def _memory_by_id(memories: dict[str, dict[str, Any]], memory_id: str) -> dict[str, Any] | None:
    if memory_id in memories:
        return memories[memory_id]
    folded = memory_id.lower()
    for key, memory in memories.items():
        if key.lower() == folded:
            return memory
    return None


def _document_evidence(cited_id: str, documents: dict[str, dict[str, str]]) -> str:
    label = f"document {cited_id} (knowledge base)"
    doc = documents.get(cited_id.lower())
    title = (doc or {}).get("title") or ""
    if title:
        return f"{label}: {title}"
    return label


def _lesson_from_document(
    cited_id: str,
    documents: dict[str, dict[str, str]],
    memories: dict[str, dict[str, Any]],
    standard_ids: set[str],
) -> dict[str, Any] | None:
    """Map a knowledge-base chunk id back to the promoted lesson it carries."""
    doc = documents.get(cited_id.lower())
    if not doc:
        return None
    memory_id = doc.get("memory_id") or ""
    if memory_id:
        memory = _memory_by_id(memories, memory_id)
        if memory is not None and _is_learning_memory(memory, standard_ids):
            return memory
    text = doc.get("text") or ""
    prefix = text.lstrip().startswith("TEAM LESSON")
    doc_rules = set(_rule_ids_in_text(text))
    if not prefix and not doc_rules:
        return None
    matches: list[dict[str, Any]] = []
    for memory in memories.values():
        if not _is_learning_memory(memory, standard_ids):
            continue
        memory_text = _memory_text(memory)
        shared = doc_rules & set(_rule_ids_in_text(memory_text))
        novel_shared = {rule for rule in shared if rule not in standard_ids}
        same_lesson = prefix and memory_text.lstrip().startswith("TEAM LESSON")
        if novel_shared or same_lesson:
            matches.append(memory)
    if not matches:
        return None
    folded = text.lower()
    for memory in matches:
        if str(memory.get("id") or "").lower() in folded:
            return memory
    return matches[0]


def _index_call_documents(
    calls: list[dict[str, Any]],
    conversation_id: str,
    datapack_id: str,
) -> dict[str, dict[str, str]]:
    """id -> {id, title, text, memory_id} from this session's search payloads."""
    index: dict[str, dict[str, str]] = {}
    for row in _matching_calls(calls, conversation_id, datapack_id):
        for key in ("result", "response", "output", "data"):
            _harvest_documents(row.get(key), index)
        for step in row.get("steps") or []:
            if isinstance(step, dict):
                _harvest_documents(step, index)
    return index


def _harvest_documents(node: Any, index: dict[str, dict[str, str]]) -> None:
    if isinstance(node, str):
        stripped = node.strip()
        if not stripped or stripped[0] not in "{[":
            return
        try:
            node = json.loads(stripped)
        except json.JSONDecodeError:
            return
    if isinstance(node, list):
        for item in node:
            _harvest_documents(item, index)
        return
    if not isinstance(node, dict):
        return
    _record_document_hit(node, index)
    for key, value in node.items():
        if isinstance(value, (dict, list)) or (isinstance(value, str) and value.strip()[:1] in "{["):
            if key in _KB_BUCKETS or key in {"results", "result", "response", "output", "data"} or isinstance(value, (dict, list)):
                _harvest_documents(value, index)


def _record_document_hit(node: dict[str, Any], index: dict[str, dict[str, str]]) -> None:
    text = _first_text_field(node, ("chunk_text", "text", "content"))
    title = _first_text_field(node, ("document_title", "filename", "document_name", "title"))
    meta = node.get("metadata_filters") if isinstance(node.get("metadata_filters"), dict) else {}
    if not meta and isinstance(node.get("metadata"), dict):
        meta = node["metadata"]
    memory_id = str(meta.get("memory_id") or node.get("memory_id") or "")
    knowledgeish = bool(text) or any(
        node.get(key) for key in ("document_title", "filename", "document_name", "document_id", "chunk_id", "chunk_text")
    )
    if not knowledgeish:
        return
    ids: list[str] = []
    for key in ("id", "document_id", "chunk_id", "chunk_uuid", "document_key"):
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            ids.append(value.strip())
    if title == text:
        title = ""
    for item in ids:
        slot = index.setdefault(item.lower(), {"id": item, "title": "", "text": "", "memory_id": ""})
        if title and not slot["title"]:
            slot["title"] = title
        if text and not slot["text"]:
            slot["text"] = text
        if memory_id and not slot["memory_id"]:
            slot["memory_id"] = memory_id


def _first_text_field(node: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _evidence_line(memory: dict[str, Any], conversations: dict[str, dict[str, Any]]) -> str:
    agent, title = _origin(memory, conversations)
    text = _excerpt(_memory_text(memory), 280)
    return f"{memory.get('id')}: {text} (written by {agent} in \"{title}\")"


def _session_check_line(view: CheckView | None) -> str:
    if view is None:
        return "Introduced violations: not recorded. Workspace total: not recorded."
    introduced = "not recorded" if view.introduced is None else str(len(view.introduced))
    total = "not recorded" if view.total is None else str(len(view.total))
    return f"Introduced violations: {introduced}. Workspace total: {total}."


def _honest_provenance(
    memory: dict[str, Any],
    session: SessionView,
    conversations: dict[str, dict[str, Any]],
    message: dict[str, Any],
    novel_by_convo: dict[str, set[str]],
    standard_ids: set[str],
    retrieved_memories: bool,
    call_log_available: bool = True,
    alias_ids: list[str] | None = None,
) -> str | None:
    claim = _provenance_line(memory, session, conversations)
    if not claim:
        return None
    if claim.startswith("not verified"):
        return claim
    if not call_log_available:
        return "not verified: call log unavailable"
    if not retrieved_memories:
        return "not verified: no search on this datapack returned memories or knowledge-base hits"
    if not _decision_cites(message, memory, novel_by_convo, standard_ids, alias_ids=alias_ids):
        return "not verified: decision does not cite the learning memory id or its rule id"
    return claim


def _decision_cites(
    message: dict[str, Any],
    memory: dict[str, Any],
    novel_by_convo: dict[str, set[str]],
    standard_ids: set[str],
    alias_ids: list[str] | None = None,
) -> bool:
    """True when retrieved, cited, or the reasoning names this lesson or its rule."""
    meta = _meta(message.get("metadata"))
    haystack = " ".join(
        [
            _flatten(meta.get("retrieved")),
            _flatten(meta.get("cited")),
            _clean(message.get("reasoning")),
        ]
    )
    folded = haystack.lower()
    memory_id = str(memory.get("id") or "")
    if memory_id and memory_id.lower() in folded:
        return True
    for alias in alias_ids or []:
        if alias and alias.lower() in folded:
            return True
    rules = _effective_rules(memory, novel_by_convo, standard_ids)
    novel = {rule for rule in rules if rule not in standard_ids}
    tokens = novel or set()
    if _meta(memory.get("metadata")).get("kind") == "learning" or _is_team_lesson(memory):
        tokens |= set(_meta_rules(_meta(memory.get("metadata"))))
    return any(rule and rule in haystack for rule in tokens)


def _session_retrieved_memories(
    calls: list[dict[str, Any]],
    conversation_id: str,
    datapack_id: str,
) -> bool:
    """Condition (a): a search on this datapack returned hits in memory or knowledge base.

    Promoted lessons are retrieved from the knowledge-base bucket, not the memory bucket.
    """
    for row in _matching_calls(calls, conversation_id, datapack_id):
        tool = str(row.get("tool") or "")
        if tool not in _SEARCH_TOOLS:
            continue
        if _as_int(row.get("memory_n")) > 0 or _as_int(row.get("kb_n")) > 0:
            return True
        for key in ("knowledge_base_n", "knowledge_n"):
            if _as_int(row.get(key)) > 0:
                return True
        for step in row.get("steps") or []:
            if not isinstance(step, dict):
                continue
            if _as_int(step.get("n")) <= 0:
                continue
            name = str(step.get("step") or "")
            if name in _MEMORY_STEPS or name in _KB_STEPS or "knowledge_base" in name:
                return True
    return False


def _matching_calls(
    calls: list[dict[str, Any]],
    conversation_id: str,
    datapack_id: str,
) -> list[dict[str, Any]]:
    matched = []
    for row in calls:
        if str(row.get("conversation_id") or "") != str(conversation_id):
            continue
        if str(row.get("datapack_id") or "") != str(datapack_id or ""):
            continue
        matched.append(row)
    return matched


def _call_search_lines(calls: list[dict[str, Any]], conversation_id: str, datapack_id: str) -> list[str]:
    rows = [
        row
        for row in _matching_calls(calls, conversation_id, datapack_id)
        if str(row.get("tool") or "") in _SEARCH_TOOLS
    ]
    rows.sort(key=lambda row: (str(row.get("at") or ""), _as_int(row.get("id"))))
    return [_format_call(row) for row in rows]


def _format_call(row: dict[str, Any]) -> str:
    tool = str(row.get("tool") or "call")
    elapsed = _as_int(row.get("ms"))
    steps = [step for step in (row.get("steps") or []) if isinstance(step, dict)]
    if steps:
        parts = [
            f"{step.get('step')} n={_as_int(step.get('n'))} ({_as_int(step.get('ms'))}ms)"
            for step in steps
        ]
        return f"{tool} {elapsed}ms: " + ", ".join(parts)
    return (
        f"{tool} {elapsed}ms: memory_n={_as_int(row.get('memory_n'))}, "
        f"kb_n={_as_int(row.get('kb_n'))}, conversation_n={_as_int(row.get('conversation_n'))}"
    )


def _as_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _flatten(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return " ".join(_flatten(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_flatten(item) for item in value)
    return str(value)


def _provenance_line(
    memory: dict[str, Any],
    session: SessionView,
    conversations: dict[str, dict[str, Any]],
) -> str | None:
    """A handoff is credited only when the learning agent and the applying agent differ.

    Same session (applying your own just-written lesson, in the same conversation) is not
    a handoff at all, so no line is printed. Same agent in a later session is a handoff
    claim that must be refused, since the guarantee is specifically cross-agent.
    """
    origin_id = str(memory.get("conversation_id") or "")
    if origin_id == session.conversation_id:
        return None
    agent, title = _origin(memory, conversations)
    if agent == session.agent_id:
        return f"not verified: learned and applied by the same agent ({agent}) in a later session"
    return f"learned by {agent} in {title}, applied by {session.agent_id} in {session.title}"


def _origin(memory: dict[str, Any], conversations: dict[str, dict[str, Any]]) -> tuple[str, str]:
    agent = str(memory.get("agent_id") or "an earlier agent")
    convo = conversations.get(str(memory.get("conversation_id") or ""))
    if convo is not None:
        title = str(convo.get("title") or "an earlier session")
        agent = str(convo.get("agent_id") or agent)
    else:
        title = "an earlier session"
    return agent, title


def _story(
    sessions: list[SessionView],
    memories: list[dict[str, Any]],
    conversations: dict[str, dict[str, Any]],
    novel_by_convo: dict[str, set[str]],
    standard_ids: set[str],
    check_before: CheckView | None,
    check_after: CheckView | None,
) -> list[str]:
    if not sessions:
        return ["No sessions yet."]
    learn_lines: list[str] = []
    seen_learn: set[str] = set()
    for memory in memories:
        rules = _effective_rules(memory, novel_by_convo, standard_ids)
        novel = {rule for rule in rules if rule not in standard_ids}
        meta = _meta(memory.get("metadata"))
        if meta.get("kind") != "learning" and not novel:
            continue
        agent, title = _origin(memory, conversations)
        if agent.startswith("carryover-"):
            continue
        label = ", ".join(sorted(novel)) or "a team lesson"
        excerpt = _excerpt(_memory_text(memory), 140)
        line = f"{agent} learned in \"{title}\" ({label}): {excerpt}"
        if line not in seen_learn:
            seen_learn.add(line)
            learn_lines.append(line)
    apply_lines: list[str] = []
    seen_apply: set[str] = set()
    for session in sessions:
        for card in session.cards:
            for line in card.provenance:
                text = line if line.endswith(".") else line + "."
                if text in seen_apply:
                    continue
                seen_apply.add(text)
                apply_lines.append(text)
    checker = _checker_sentence(check_before, check_after)
    body_limit = _STORY_LIMIT - (1 if checker else 0)
    trimmed = (apply_lines + learn_lines)[:body_limit]
    if checker:
        trimmed.append(checker)
    return trimmed[:_STORY_LIMIT]


def _checker_sentence(before: CheckView | None, after: CheckView | None) -> str | None:
    parts = []
    if before is not None:
        parts.append("Session 1 " + _check_phrase(before))
    if after is not None:
        parts.append("Session 2 " + _check_phrase(after))
    if not parts:
        return None
    return ". ".join(parts) + "."


def _check_phrase(view: CheckView) -> str:
    if view.introduced is None:
        introduced = "introduced violations not recorded"
    else:
        introduced = f"introduced {len(view.introduced)} violation(s)"
    if view.total is None:
        total = "total not recorded"
    else:
        total = f"{len(view.total)} total"
    return f"{introduced}, {total}"


def _audit(
    sessions: list[SessionView],
    cards: list[DecisionCard],
    memories: list[dict[str, Any]],
    metrics: dict[str, Any] | None,
    check_before: CheckView | None,
    check_after: CheckView | None,
    *,
    call_count: int = 0,
    call_log_available: bool = True,
) -> list[str]:
    metrics = metrics or {}
    promoted = sum(1 for row in memories if row.get("promoted") or row.get("promoted_to_kb_at"))
    private = len(memories) - promoted
    retrievals = sum(len(session.searches) for session in sessions)
    rules = sorted({rule for card in cards for rule in card.rules})
    lines = [
        f"Sessions: {len(sessions)}.",
        f"Decisions: {len(cards)}.",
        f"Searches in the call log: {retrievals}.",
        f"Memories added (not promoted): {private}.",
        f"Memories promoted: {promoted}.",
        "Rules covered: " + (", ".join(rules) if rules else "none") + ".",
    ]
    if call_log_available:
        lines.append(f"Call log rows for these sessions on this datapack: {call_count}.")
    else:
        lines.append("Call log: unavailable.")
    lines.extend(_check_audit_lines("Session 1", check_before))
    lines.extend(_check_audit_lines("Session 2", check_after))
    lines.extend(_metric_lines(metrics))
    return lines


def _check_audit_lines(label: str, view: CheckView | None) -> list[str]:
    if view is None:
        return [
            f"{label} introduced violations: not recorded.",
            f"{label} total violations: not recorded.",
        ]
    introduced = "not recorded" if view.introduced is None else str(len(view.introduced))
    total = "not recorded" if view.total is None else str(len(view.total))
    return [
        f"{label} introduced violations: {introduced}.",
        f"{label} total violations: {total}.",
    ]


def _metric_lines(metrics: dict[str, Any]) -> list[str]:
    size = metrics.get("context_size") if isinstance(metrics.get("context_size"), dict) else {}
    knowledge = size.get("knowledge") if isinstance(size.get("knowledge"), dict) else {}
    remembered = size.get("memories") if isinstance(size.get("memories"), dict) else {}
    conversations = size.get("conversations") if isinstance(size.get("conversations"), dict) else {}
    efficiency = metrics.get("context_efficiency") if isinstance(metrics.get("context_efficiency"), dict) else {}
    relevance = metrics.get("context_relevance") if isinstance(metrics.get("context_relevance"), dict) else {}
    return [
        (
            "Context size: "
            f"{size.get('tokens', 0)} tokens "
            f"(knowledge {knowledge.get('tokens', 0)}, "
            f"memories {remembered.get('tokens', 0)}, "
            f"conversations {conversations.get('tokens', 0)})."
        ),
        (
            "Context efficiency: "
            f"sent {efficiency.get('tokens_sent', 0)}, "
            f"saved {efficiency.get('tokens_saved', 0)}."
        ),
        (
            "Context relevance: "
            f"high {relevance.get('high', 0)}, "
            f"mid {relevance.get('mid', 0)}, "
            f"low {relevance.get('low', 0)}."
        ),
        f"Searches recorded by Meko: {metrics.get('searches', 0)}.",
    ]


def _markdown(report: Report) -> str:
    lines = [f"# Decision story", "", f"Datapack: {report.datapack_name}", ""]
    for line in report.story:
        lines.append(f"- {line}")
    lines.extend(["", "# Decisions", ""])
    if not report.sessions:
        lines.append("No decisions yet.")
        lines.append("")
    for session in report.sessions:
        lines.append(f"## {session.agent_id} — {session.title}")
        lines.append("")
        if session.created_at:
            lines.append(f"When: {session.created_at}")
            lines.append("")
        if session.check_line:
            lines.append(session.check_line)
            lines.append("")
        lines.append("Searches and retrievals:")
        if session.searches:
            for search in session.searches:
                lines.append(f"- {search}")
        else:
            lines.append("- None logged.")
        lines.append("")
        if not session.cards:
            lines.append("No decisions logged in this session.")
            lines.append("")
        for card in session.cards:
            lines.extend(_card_markdown(card))
    lines.extend(["# Audit report", ""])
    for line in report.audit_lines:
        lines.append(f"- {line}")
    lines.append("")
    return "\n".join(lines)


def _card_markdown(card: DecisionCard) -> list[str]:
    lines = [
        "### Decision",
        "",
        card.decision or "(no decision text recorded)",
        "",
    ]
    if card.asked:
        lines.extend([f"Asked: {card.asked}", ""])
    lines.extend(["**Why:**", "", card.why or "(no reason recorded)", "", "**Evidence:**", ""])
    if card.evidence:
        for item in card.evidence:
            lines.append(f"- {item}")
    else:
        lines.append("- None recorded.")
    for line in card.provenance:
        lines.append(f"- {line}")
    lines.extend(["", "**Plan:**", ""])
    if card.plan:
        for step in card.plan:
            lines.append(f"- {step}")
    else:
        lines.append("- None recorded.")
    lines.extend(
        [
            "",
            "**Files:** " + (", ".join(card.files) if card.files else "none"),
            "",
            "**Rules:** " + (", ".join(card.rules) if card.rules else "none"),
            "",
        ]
    )
    return lines


def _html(report: Report) -> str:
    story = "".join(f"<li>{html.escape(line)}</li>" for line in report.story)
    sessions = []
    if not report.sessions:
        sessions.append("<p>No decisions yet.</p>")
    for session in report.sessions:
        searches = session.searches or ["None logged."]
        search_html = "".join(f"<li>{html.escape(item)}</li>" for item in searches)
        cards = "".join(_card_html(card) for card in session.cards) or "<p>No decisions logged in this session.</p>"
        when = f"<p class=\"when\">When: {html.escape(session.created_at)}</p>" if session.created_at else ""
        check = f"<p>{html.escape(session.check_line)}</p>" if session.check_line else ""
        sessions.append(
            "<section>"
            f"<h2>{html.escape(session.agent_id)} — {html.escape(session.title)}</h2>"
            f"{when}"
            f"{check}"
            "<h3>Searches and retrievals</h3>"
            f"<ul>{search_html}</ul>"
            f"{cards}"
            "</section>"
        )
    audit = "".join(f"<li>{html.escape(line)}</li>" for line in report.audit_lines)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Carryover decision story</title>
<style>
  body {{
    font-family: Georgia, "Iowan Old Style", serif;
    max-width: 42rem;
    margin: 2rem auto;
    padding: 0 1rem 3rem;
    line-height: 1.45;
    color: #1c1c1c;
    background: #fff;
  }}
  h1 {{ font-size: 1.7rem; margin-bottom: 0.4rem; }}
  h2 {{ font-size: 1.25rem; margin-top: 2rem; }}
  h3 {{ font-size: 1.05rem; margin-bottom: 0.2rem; }}
  .story {{
    background: #f4f1ea;
    padding: 0.8rem 1.1rem;
    border-radius: 6px;
  }}
  article {{
    border: 1px solid #d5d0c8;
    padding: 0.8rem 1rem;
    margin: 0.8rem 0 1.2rem;
    border-radius: 6px;
  }}
  .provenance {{ font-weight: bold; }}
  .label {{ font-weight: bold; margin-top: 0.6rem; }}
</style>
</head>
<body>
<h1>Decision story</h1>
<p>Datapack: {html.escape(report.datapack_name)}</p>
<ul class="story">
{story}
</ul>
<h1>Decisions</h1>
{''.join(sessions)}
<h1>Audit report</h1>
<ul>
{audit}
</ul>
</body>
</html>
"""


def _card_html(card: DecisionCard) -> str:
    evidence = card.evidence or ["None recorded."]
    evidence_html = "".join(f"<li>{html.escape(item)}</li>" for item in evidence)
    provenance_html = "".join(f"<li class=\"provenance\">{html.escape(item)}</li>" for item in card.provenance)
    plan = card.plan or ["None recorded."]
    plan_html = "".join(f"<li>{html.escape(step)}</li>" for step in plan)
    asked = f"<p>Asked: {html.escape(card.asked)}</p>" if card.asked else ""
    return (
        "<article>"
        "<h3>Decision</h3>"
        f"<p>{html.escape(card.decision or '(no decision text recorded)')}</p>"
        f"{asked}"
        "<p class=\"label\">Why</p>"
        f"<p>{html.escape(card.why or '(no reason recorded)')}</p>"
        "<p class=\"label\">Evidence</p>"
        f"<ul>{evidence_html}{provenance_html}</ul>"
        "<p class=\"label\">Plan</p>"
        f"<ul>{plan_html}</ul>"
        f"<p><span class=\"label\">Files:</span> {html.escape(', '.join(card.files) if card.files else 'none')}</p>"
        f"<p><span class=\"label\">Rules:</span> {html.escape(', '.join(card.rules) if card.rules else 'none')}</p>"
        "</article>"
    )


def _explain_decision(card: DecisionCard) -> str:
    paragraphs = [
        f"{card.agent_id} made this decision in the session \"{card.session_title}\".",
        f"They were asked: {card.asked or 'the task was not recorded.'}",
        f"They did this: {card.decision or 'the change was not recorded.'}",
        f"They did it because: {card.why or 'they did not record a reason.'}",
    ]
    if card.plan:
        steps = " ".join(f"{index}. {step}" for index, step in enumerate(card.plan, 1))
        paragraphs.append(f"Plan: {steps}")
    paragraphs.append("Files: " + (", ".join(card.files) if card.files else "none recorded") + ".")
    paragraphs.append("Rules: " + (", ".join(card.rules) if card.rules else "none recorded") + ".")
    if card.provenance:
        paragraphs.append(" ".join(sentence + "." for sentence in card.provenance))
    elif card.evidence:
        paragraphs.append("Evidence: " + " ".join(card.evidence))
    return "\n\n".join(paragraphs) + "\n"


def _explain_memory(report: Report, memory: dict[str, Any]) -> str:
    agent = str(memory.get("agent_id") or "an agent")
    title = "an earlier session"
    for session in report.sessions:
        if session.conversation_id == str(memory.get("conversation_id") or ""):
            agent = session.agent_id
            title = session.title
            break
    paragraphs = [
        f"This lesson was stored by {agent} in the session \"{title}\".",
        _memory_text(memory) or "(empty lesson)",
    ]
    applications = []
    memory_id = str(memory.get("id") or "")
    for session in report.sessions:
        for card in session.cards:
            used = memory_id and any(memory_id in item for item in card.evidence + card.provenance)
            if used or any(memory_id in line for line in card.provenance):
                applications.append(
                    f"Applied by {card.agent_id} in \"{card.session_title}\": {card.decision or card.why}"
                )
    if applications:
        paragraphs.append(" ".join(applications))
    else:
        paragraphs.append("No later decision in this datapack cites it yet.")
    return "\n\n".join(paragraphs) + "\n"


def _conversation_id(payload: Any) -> str:
    if isinstance(payload, dict):
        for key in ("id", "conversation_id"):
            if payload.get(key):
                return str(payload[key])
    raise MekoError("conversation_create returned no id")


def _rows(payload: Any, key: str) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        rows = payload.get(key)
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]
        for alt in ("results", "memories", "promoted_memories"):
            rows = payload.get(alt)
            if isinstance(rows, list):
                return [row for row in rows if isinstance(row, dict)]
    return []


def _meta(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _meta_rules(meta: dict[str, Any]) -> list[str]:
    found: list[str] = []
    raw = meta.get("rule_ids")
    if isinstance(raw, str):
        raw = [raw]
    if isinstance(raw, list):
        found.extend(str(item) for item in raw if item)
    if meta.get("rule_id"):
        found.append(str(meta["rule_id"]))
    return found


def _rule_ids_in_text(text: str) -> list[str]:
    return _RULE.findall(text or "")


def _memory_text(memory: dict[str, Any]) -> str:
    for key in ("data", "memory", "text"):
        value = memory.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _blob(message: dict[str, Any]) -> str:
    return " ".join(_clean(message.get(key)) for key in ("input", "output", "reasoning"))


def _plan(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return []


def _clean(value: Any) -> str:
    return str(value).strip() if value else ""


def _excerpt(text: str, limit: int) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"


def _unique(items: Any) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        text = str(item).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        ordered.append(text)
    return ordered
