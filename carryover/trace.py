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

from carryover.meko import MekoError
from carryover.seed import _find_datapack
from carryover.standards import load_standards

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
    check_before: list[Any] | None,
    check_after: list[Any] | None,
    standard_ids: set[str],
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
            )
            session.cards.append(card)
            cards.append(card)
            session.searches.extend(card.searches)
        session.searches = _unique(session.searches)
        prior.add(session.conversation_id)
    story = _story(sessions, memories, by_convo, novel_by_convo, standard_ids, check_before, check_after)
    audit = _audit(sessions, cards, memories, metrics, check_before, check_after)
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
    report = render_trace(
        datapack_name=datapack_name,
        conversations=conversations,
        memories=memories,
        metrics=metrics if isinstance(metrics, dict) else {},
        check_before=before,
        check_after=after,
        standard_ids=standard_ids,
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


def _read_check(path: Path) -> list[Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("violations"), list):
        return payload["violations"]
    return None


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
) -> DecisionCard:
    meta = _meta(message.get("metadata"))
    rules = _unique(_meta_rules(meta) + _rule_ids_in_text(_blob(message)))
    evidence: list[str] = []
    provenance: list[str] = []
    linked: set[str] = set()
    for memory_id in _cited_ids(message, set(memories)):
        memory = memories.get(memory_id)
        if memory is None:
            evidence.append(f"Cited memory {memory_id}, which is not in the datapack listing.")
            continue
        linked.add(memory_id)
        evidence.append(_evidence_line(memory, conversations))
        line = _provenance_line(memory, session, conversations)
        if line and _worth_provenance(memory, standard_ids):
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
        line = _provenance_line(memory, session, conversations)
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
    if meta.get("kind") == "learning":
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
    pure_standard = bool(rules) and rules <= standard_ids and kind != "learning"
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


def _cited_ids(message: dict[str, Any], known: set[str]) -> list[str]:
    meta = _meta(message.get("metadata"))
    found: list[str] = []
    for key in ("memory_id", "memory_ids", "retrieved_memory_ids", "evidence_ids"):
        found.extend(_string_list(meta.get(key)))
    for key in ("retrieved", "retrievals", "context", "searches"):
        found.extend(_ids_in_retrieved(meta.get(key)))
    text = " ".join(_clean(message.get(key)) for key in ("reasoning", "output", "input"))
    known_folded = {item.lower(): item for item in known}
    for match in _UUID.findall(text):
        canonical = known_folded.get(match.lower())
        if canonical:
            found.append(canonical)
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


def _evidence_line(memory: dict[str, Any], conversations: dict[str, dict[str, Any]]) -> str:
    agent, title = _origin(memory, conversations)
    text = _excerpt(_memory_text(memory), 280)
    return f"{memory.get('id')}: {text} (written by {agent} in \"{title}\")"


def _provenance_line(
    memory: dict[str, Any],
    session: SessionView,
    conversations: dict[str, dict[str, Any]],
) -> str | None:
    origin_id = str(memory.get("conversation_id") or "")
    same_session = origin_id == session.conversation_id
    agent, title = _origin(memory, conversations)
    same_agent = agent == session.agent_id
    if same_session and same_agent:
        return None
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
    check_before: list[Any] | None,
    check_after: list[Any] | None,
) -> list[str]:
    if not sessions:
        return ["No sessions yet."]
    lines: list[str] = []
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
            lines.append(line)
    seen_apply: set[str] = set()
    for session in sessions:
        for card in session.cards:
            for line in card.provenance:
                if line in seen_apply:
                    continue
                seen_apply.add(line)
                lines.append(line + ".")
    checker = _checker_sentence(check_before, check_after)
    body_limit = _STORY_LIMIT - (1 if checker else 0)
    trimmed = lines[:body_limit]
    if checker:
        trimmed.append(checker)
    return trimmed[:_STORY_LIMIT]


def _checker_sentence(before: list[Any] | None, after: list[Any] | None) -> str | None:
    if before is None and after is None:
        return None
    if before is not None and after is not None:
        return (
            f"The warehouse checker found {len(before)} problem(s) after the first session "
            f"and {len(after)} after the second."
        )
    if before is not None:
        return f"The warehouse checker found {len(before)} problem(s) after the first session."
    return f"The warehouse checker found {len(after or [])} problem(s) after the second session."


def _audit(
    sessions: list[SessionView],
    cards: list[DecisionCard],
    memories: list[dict[str, Any]],
    metrics: dict[str, Any] | None,
    check_before: list[Any] | None,
    check_after: list[Any] | None,
) -> list[str]:
    metrics = metrics or {}
    promoted = sum(1 for row in memories if row.get("promoted") or row.get("promoted_to_kb_at"))
    private = len(memories) - promoted
    retrievals = sum(len(session.searches) for session in sessions)
    rules = sorted({rule for card in cards for rule in card.rules})
    lines = [
        f"Sessions: {len(sessions)}.",
        f"Decisions: {len(cards)}.",
        f"Retrievals logged on decisions: {retrievals}.",
        f"Memories added (not promoted): {private}.",
        f"Memories promoted: {promoted}.",
        "Rules covered: " + (", ".join(rules) if rules else "none") + ".",
    ]
    if check_before is None:
        lines.append("Violations before (out/check-session1.json): not recorded.")
    else:
        lines.append(f"Violations before (out/check-session1.json): {len(check_before)}.")
    if check_after is None:
        lines.append("Violations after (out/check-session2.json): not recorded.")
    else:
        lines.append(f"Violations after (out/check-session2.json): {len(check_after)}.")
    lines.extend(_metric_lines(metrics))
    return lines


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
        sessions.append(
            "<section>"
            f"<h2>{html.escape(session.agent_id)} — {html.escape(session.title)}</h2>"
            f"{when}"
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
