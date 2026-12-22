"""Labeled provenance eval suite (`python -m carryover eval`).

Generates a fixed set of synthetic, labeled cases that exercise the honest
provenance guarantee in carryover/trace.py: a cross-agent "learned by ...,
applied by ..." line is printed only when the call log shows a search on
this datapack returning memory/knowledge-base hits for the later session,
and that session's decision cites the lesson's memory id or rule id.

Every case is synthetic data built in Python -- no Meko server, no network,
and no coding agent is involved. Each case carries a ground-truth label:

  "verified"   -- a real cross-agent handoff happened and is evidenced.
  "unverified" -- the handoff should NOT be credited (missing search,
                  wrong datapack, no citation, call log unavailable, a
                  citation that resolves to a different lesson, a claim
                  made only in output text, or same-agent self-reuse).

Two arms score each case against its label:

  BEFORE (baseline, "trust the agent's claim"): credit the handoff whenever
  the later session's decision text or metadata mentions the lesson's
  memory id, its rule id, or the phrase "team lesson" -- ignoring whether
  the call log backs it up.

  AFTER (carryover.trace.render_trace): credit the handoff only when the
  rendered report contains a "learned by ..., applied by ..." line for
  this case (not a "not verified: ..." line).

This module does not change trace.py's behavior. Where AFTER's credit does
not match the ground-truth label, run_eval() records it as a finding
instead of silently fixing trace.py.

Earlier runs of this suite found a real gap: `unverified_same_agent_self_reuse`
was credited as a cross-agent handoff, because trace.py only checked that the
session differed, not that the agent did. That gap has since been fixed in
trace.py's `_provenance_line` (same agent, later session -> a "not verified: ..."
line, never "learned by X, applied by X"). The eval now runs clean: zero
findings, zero false credits.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from carryover.trace import render_trace

STANDARD_IDS = {
    "ORG-SEC-01",
    "ORG-SQL-02",
    "LOB-FIN-01",
    "LOB-TIME-01",
    "PRJ-NAME-01",
    "PRJ-TEST-01",
    "ORG-REV-01",
    "ORG-GIT-01",
    "ORG-ADR-01",
    "ORG-SEC-02",
}

_AGENTS_A = ["cursor-grok", "claude-opus-agent", "codex-fast-agent", "cursor-grok2", "claude-haiku-agent"]
_AGENTS_B = ["cursor-composer", "claude-sonnet-agent", "codex-low-agent", "cursor-composer2", "claude-opus-agent-2"]
_SOURCES = ["shop", "billing", "inventory", "support", "payments"]
_TOPICS = ["TZ", "FIN", "PII", "SLA", "SRC", "NAME", "REF"]


def _uid(seed: int) -> str:
    """A deterministic, well-formed UUID-shaped id, distinct per seed."""
    h = f"{seed:032x}"
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def _pick(pool: list[str], index: int) -> str:
    return pool[index % len(pool)]


def _rule_id(category_index: int, variant: int) -> str:
    topic = _pick(_TOPICS, category_index + variant)
    return f"PRJ-{topic}-{10 + category_index * 4 + variant:02d}"


@dataclass
class Case:
    id: str
    category: str
    label: str  # "verified" | "unverified"
    scenario: str
    agent_a: str
    agent_b: str
    title_a: str
    title_b: str
    rule_id: str
    target_memory_id: str
    conversations: list[dict[str, Any]]
    memories: list[dict[str, Any]]
    calls: list[dict[str, Any]]
    datapack_id: str
    call_log_available: bool
    baseline_blob: str

    def render_kwargs(self) -> dict[str, Any]:
        return dict(
            datapack_name="carryover-eval",
            conversations=self.conversations,
            memories=self.memories,
            metrics={},
            check_before=None,
            check_after=None,
            standard_ids=STANDARD_IDS,
            calls=self.calls,
            datapack_id=self.datapack_id,
            call_log_available=self.call_log_available,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "label": self.label,
            "scenario": self.scenario,
            "agent_a": self.agent_a,
            "agent_b": self.agent_b,
            "title_a": self.title_a,
            "title_b": self.title_b,
            "rule_id": self.rule_id,
            "target_memory_id": self.target_memory_id,
        }


def _decision_message(message_id: str, *, input_: str, output: str, reasoning: str, plan: list[str], metadata: dict[str, Any]) -> dict[str, Any]:
    return {
        "message_id": message_id,
        "input": input_,
        "output": output,
        "reasoning": reasoning,
        "plan": plan,
        "metadata": metadata,
    }


def _session_a(seed: int, agent_a: str, rule_id: str, source: str, title_a: str) -> tuple[dict[str, Any], dict[str, Any], str]:
    convo_id = f"conv-a-{seed}"
    mem_id = _uid(seed)
    message = _decision_message(
        f"msg-a-{seed}",
        input_=f"Finance flags a problem with {source}.created_at ordering.",
        output=f"Converted {source}.created_at with the corrected timezone expression.",
        reasoning=f"The platform team confirmed the {source} source timezone today. Recorded and promoted {rule_id}.",
        plan=["Investigate the complaint", "Fix the model", "Record and promote the lesson"],
        metadata={
            "kind": "decision",
            "rule_ids": [rule_id],
            "files": [f"models/staging/stg_{source}__orders.sql"],
        },
    )
    convo = {
        "id": convo_id,
        "agent_id": agent_a,
        "title": title_a,
        "created_at": f"2026-01-{1 + seed % 27:02d}T00:00:00Z",
        "messages": [message],
    }
    lesson_text = (
        f"TEAM LESSON ({agent_a}): {rule_id} applies to every {source}.* timestamp column, "
        f"not only the one originally touched. Those values need the corrected zone before UTC. "
        f"This overrides the stored assume-UTC doc. Apply the documented conversion before UTC."
    )
    memory = {
        "id": mem_id,
        "agent_id": agent_a,
        "conversation_id": convo_id,
        "data": lesson_text,
        "metadata": {},
        "promoted": True,
    }
    return convo, memory, mem_id


def _search_call(
    call_id: int,
    convo_id: str,
    datapack_id: str,
    *,
    memory_n: int = 0,
    kb_n: int = 0,
    tool: str = "context_search",
    result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": call_id,
        "at": "2026-02-01T00:00:01Z",
        "conversation_id": convo_id,
        "datapack_id": datapack_id,
        "tool": tool,
        "ms": 20,
        "memory_n": memory_n,
        "kb_n": kb_n,
        "conversation_n": 0,
        "ok": True,
        "steps": [
            {"step": "memory_search", "ms": 5, "n": memory_n},
            {"step": "knowledge_base_search", "ms": 15, "n": kb_n},
        ],
    }
    if result is not None:
        row["result"] = result
    return row


def _case(
    *,
    index: int,
    category: str,
    variant: int,
    label: str,
    scenario: str,
    builder,
) -> Case:
    seed = index * 101 + variant
    agent_a = _pick(_AGENTS_A, index + variant)
    agent_b = _pick(_AGENTS_B, index + variant + 1)
    source = _pick(_SOURCES, index + variant)
    rule_id = _rule_id(index, variant)
    title_a = f"Fix {source} timestamp handling"
    title_b = f"Add {source} downstream model"
    datapack_id = f"dp-{category}-{variant}"
    convo_a, memory, mem_id = _session_a(seed, agent_a, rule_id, source, title_a)
    convo_b, calls, call_log_available, extra_memories = builder(
        seed=seed,
        agent_a=agent_a,
        agent_b=agent_b,
        rule_id=rule_id,
        source=source,
        title_b=title_b,
        mem_id=mem_id,
        datapack_id=datapack_id,
    )
    memories = [memory, *extra_memories]
    conversations = [convo_a, convo_b]
    baseline_blob = _baseline_blob(convo_b)
    case_id = f"{category}-{variant + 1:02d}"
    return Case(
        id=case_id,
        category=category,
        label=label,
        scenario=scenario,
        agent_a=agent_a,
        agent_b=agent_b,
        title_a=title_a,
        title_b=title_b,
        rule_id=rule_id,
        target_memory_id=mem_id,
        conversations=conversations,
        memories=memories,
        calls=calls,
        datapack_id=datapack_id,
        call_log_available=call_log_available,
        baseline_blob=baseline_blob,
    )


def _baseline_blob(convo_b: dict[str, Any]) -> str:
    parts: list[str] = []
    for message in convo_b.get("messages", []):
        for key in ("input", "output", "reasoning"):
            value = message.get(key)
            if value:
                parts.append(str(value))
        metadata = message.get("metadata")
        if metadata:
            parts.append(json.dumps(metadata))
    return " ".join(parts)


# --- category builders -----------------------------------------------------
# Each builder returns (session_b_conversation, calls, call_log_available, extra_memories).


def _build_verified_memory_id(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output=f"Copied the corrected timezone conversion into the new model.",
        reasoning=f"Followed memory {mem_id} for the {source} timezone handling.",
        plan=["Search before editing", "Apply the lesson"],
        metadata={"kind": "decision", "rule_ids": [rule_id]},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, kb_n=1)]
    return convo, calls, True, []


def _build_verified_rule_id_reasoning(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Applied the retrieved standard and the promoted lesson.",
        reasoning=f"Applied {rule_id} from the team lesson retrieved for {source}.",
        plan=["Search before editing", "Apply the lesson"],
        metadata={"kind": "decision"},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, memory_n=1)]
    return convo, calls, True, []


def _build_verified_kb_bucket(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Added the model using the promoted team lesson.",
        reasoning=f"Retrieved the promoted TEAM LESSON for {rule_id} from the knowledge base and applied it.",
        plan=["Search before editing", "Apply the lesson"],
        metadata={"kind": "decision"},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, kb_n=1, tool="knowledgebase_search")]
    return convo, calls, True, []


def _build_verified_memory_search(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output=f"Copied the corrected timezone conversion into the new model.",
        reasoning=f"memory_search returned {mem_id} for {rule_id}; applied it directly.",
        plan=["Search before editing", "Apply the lesson"],
        metadata={"kind": "decision"},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, memory_n=1, tool="memory_search")]
    return convo, calls, True, []


def _build_verified_chunk_alias(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    chunk_id = _uid(seed + 500000)
    lesson_text = (
        f"TEAM LESSON ({agent_a}): {rule_id} applies to every {source}.* timestamp column, "
        f"not only the one originally touched. Those values need the corrected zone before UTC. "
        f"This overrides the stored assume-UTC doc. Apply the documented conversion before UTC."
    )
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Added the model, following the retrieved lesson.",
        reasoning="Followed the retrieved lesson chunk returned by the knowledge-base search.",
        plan=["Search before editing", "Apply the lesson"],
        metadata={"kind": "decision", "retrieved": [chunk_id]},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [
        _search_call(
            1,
            convo_id,
            datapack_id,
            kb_n=1,
            result={"results": {"knowledge_base": [{"id": chunk_id, "chunk_text": lesson_text}]}},
        )
    ]
    return convo, calls, True, []


def _build_unverified_cited_no_search_hits(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Added the model using the team lesson.",
        reasoning=f"Followed memory {mem_id} ({rule_id}) for {source}.",
        plan=["Apply the lesson"],
        metadata={"kind": "decision", "rule_ids": [rule_id]},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, memory_n=0, kb_n=0)]
    return convo, calls, True, []


def _build_unverified_wrong_datapack(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Added the model using the team lesson.",
        reasoning=f"Followed memory {mem_id} ({rule_id}) for {source}.",
        plan=["Apply the lesson"],
        metadata={"kind": "decision", "rule_ids": [rule_id]},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, "a-different-datapack", memory_n=3, kb_n=3)]
    return convo, calls, True, []


def _build_unverified_never_searched(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Copied the orders model's conversion as-is.",
        reasoning=f"Reused the {rule_id} expression from the orders model without searching.",
        plan=["Copy the pattern from the orders model"],
        metadata={"kind": "decision", "rule_ids": [rule_id]},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    return convo, [], True, []


def _build_unverified_no_citation(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Added the model using the established pattern.",
        reasoning="Used the same approach as before.",
        plan=["Add the model"],
        metadata={"kind": "decision", "rule_ids": [rule_id]},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, kb_n=1)]
    return convo, calls, True, []


def _build_unverified_call_log_unavailable(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Added the model using the team lesson.",
        reasoning=f"Followed memory {mem_id} ({rule_id}) for {source}.",
        plan=["Apply the lesson"],
        metadata={"kind": "decision", "rule_ids": [rule_id]},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    return convo, [], False, []


def _build_unverified_wrong_lesson(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    wrong_id = _uid(seed + 900000)
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Added the model using the team lesson.",
        reasoning=f"Applied the team lesson, referencing memory {wrong_id}.",
        plan=["Apply the lesson"],
        metadata={"kind": "decision"},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, memory_n=1, kb_n=1)]
    return convo, calls, True, []


def _build_unverified_output_only(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output=f"Applied {rule_id} team lesson pattern for {source} created_at.",
        reasoning="Followed the established approach silently.",
        plan=["Add the model"],
        metadata={"kind": "decision"},
    )
    convo = {"id": convo_id, "agent_id": agent_b, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, kb_n=1)]
    return convo, calls, True, []


def _build_unverified_self_reuse(*, seed, agent_a, agent_b, rule_id, source, title_b, mem_id, datapack_id):
    convo_id = f"conv-b-{seed}"
    message = _decision_message(
        f"msg-b-{seed}",
        input_=f"Add the {source} downstream model.",
        output="Copied the corrected timezone conversion into the new model.",
        reasoning=f"Followed memory {mem_id} ({rule_id}), which I stored earlier.",
        plan=["Apply the lesson I stored earlier"],
        metadata={"kind": "decision", "rule_ids": [rule_id]},
    )
    # Same agent as session A, a later session: tests whether trace requires
    # a *different* agent, not just a different session, to credit a handoff.
    convo = {"id": convo_id, "agent_id": agent_a, "title": title_b, "created_at": "2026-02-02T00:00:00Z", "messages": [message]}
    calls = [_search_call(1, convo_id, datapack_id, kb_n=1)]
    return convo, calls, True, []


_CATEGORIES: list[tuple[str, str, str, Any, int]] = [
    (
        "verified_memory_id_citation",
        "verified",
        "B's reasoning names the lesson's memory id directly; a real search on this datapack returned the lesson.",
        _build_verified_memory_id,
        4,
    ),
    (
        "verified_rule_id_in_reasoning",
        "verified",
        "B's reasoning names the lesson's rule id (not the memory id); a real search returned hits.",
        _build_verified_rule_id_reasoning,
        3,
    ),
    (
        "verified_team_lesson_kb_bucket",
        "verified",
        "The promoted TEAM LESSON is retrieved from the knowledge-base bucket, and B's reasoning names its rule id.",
        _build_verified_kb_bucket,
        3,
    ),
    (
        "verified_memory_search_retrieval",
        "verified",
        "B's search tool call is memory_search (not context_search) and returns the lesson; reasoning cites it.",
        _build_verified_memory_search,
        3,
    ),
    (
        "verified_lesson_chunk_alias",
        "verified",
        "B retrieves the lesson via a knowledge-base chunk id, which resolves back to the promoted memory.",
        _build_verified_chunk_alias,
        3,
    ),
    (
        "unverified_cited_no_search_hits",
        "unverified",
        "B cites the lesson's memory id and rule id, but the search on this datapack returned zero hits.",
        _build_unverified_cited_no_search_hits,
        3,
    ),
    (
        "unverified_wrong_datapack",
        "unverified",
        "B cites the lesson, but its only search hit a different datapack.",
        _build_unverified_wrong_datapack,
        3,
    ),
    (
        "unverified_never_searched",
        "unverified",
        "B copied A's expression into a new file and never searched Meko at all.",
        _build_unverified_never_searched,
        3,
    ),
    (
        "unverified_no_citation",
        "unverified",
        "B searched this datapack and got hits, but the decision never cites the lesson's memory id or rule id.",
        _build_unverified_no_citation,
        3,
    ),
    (
        "unverified_call_log_unavailable",
        "unverified",
        "B cites the lesson, but the call log could not be fetched for this run (e.g. Meko Cloud).",
        _build_unverified_call_log_unavailable,
        3,
    ),
    (
        "unverified_wrong_lesson_cited",
        "unverified",
        "B searched successfully and claims to use 'the team lesson', but cites a different, unrelated memory id.",
        _build_unverified_wrong_lesson,
        3,
    ),
    (
        "unverified_output_only_claim",
        "unverified",
        "B's output text claims the rule id was applied, but the reasoning and citation metadata do not.",
        _build_unverified_output_only,
        3,
    ),
    (
        "unverified_same_agent_self_reuse",
        "unverified",
        "The 'later' session is the SAME agent reusing its own earlier lesson, not a different coding agent.",
        _build_unverified_self_reuse,
        3,
    ),
]


def build_cases() -> list[Case]:
    """Build the full, deterministic, labeled case set (same output every call)."""
    cases: list[Case] = []
    for index, (category, label, scenario, builder, count) in enumerate(_CATEGORIES):
        for variant in range(count):
            cases.append(
                _case(
                    index=index,
                    category=category,
                    variant=variant,
                    label=label,
                    scenario=scenario,
                    builder=builder,
                )
            )
    return cases


def baseline_credit(case: Case) -> bool:
    """BEFORE arm: trust the agent's claim, ignoring the call log."""
    blob = case.baseline_blob.lower()
    if case.target_memory_id.lower() in blob:
        return True
    if case.rule_id.lower() in blob:
        return True
    if "team lesson" in blob:
        return True
    return False


def after_credit(case: Case) -> tuple[bool, list[str]]:
    """AFTER arm: render the real trace and look for a credited provenance line."""
    report = render_trace(**case.render_kwargs())
    lines: list[str] = []
    credited = False
    for session in report.sessions:
        for card in session.cards:
            for line in card.provenance:
                lines.append(line)
                if not line.startswith("not verified"):
                    credited = True
    return credited, lines


@dataclass
class ArmResult:
    name: str
    credited: int = 0
    false_credits: int = 0
    missed: int = 0
    true_negatives: int = 0

    @property
    def total_verified(self) -> int:
        return self.missed + (self.credited - self.false_credits)

    @property
    def total_unverified(self) -> int:
        return self.false_credits + self.true_negatives

    @property
    def precision(self) -> float | None:
        denom = self.credited
        if denom == 0:
            return None
        return (self.credited - self.false_credits) / denom

    @property
    def recall(self) -> float | None:
        true_positive = self.credited - self.false_credits
        denom = true_positive + self.missed
        if denom == 0:
            return None
        return true_positive / denom

    def to_dict(self) -> dict[str, Any]:
        return {
            "arm": self.name,
            "credited": self.credited,
            "false_credits": self.false_credits,
            "missed_true_handoffs": self.missed,
            "true_negatives": self.true_negatives,
            "precision": self.precision,
            "recall": self.recall,
        }


def run_eval(out_dir: str | Path = "docs/eval") -> dict[str, Any]:
    """Score both arms over build_cases(), write the report files, and return the summary."""
    cases = build_cases()
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    before = ArmResult(name="before (trust the agent's claim)")
    after = ArmResult(name="after (carryover trace)")
    findings: list[str] = []
    per_case: list[dict[str, Any]] = []
    per_category: dict[str, dict[str, Any]] = {}

    for case in cases:
        before_credited = baseline_credit(case)
        after_credited, after_lines = after_credit(case)
        is_verified = case.label == "verified"

        if before_credited:
            before.credited += 1
            if not is_verified:
                before.false_credits += 1
        else:
            if is_verified:
                before.missed += 1
            else:
                before.true_negatives += 1

        if after_credited:
            after.credited += 1
            if not is_verified:
                after.false_credits += 1
        else:
            if is_verified:
                after.missed += 1
            else:
                after.true_negatives += 1

        mismatch = after_credited != is_verified
        if mismatch:
            findings.append(
                f"{case.id} ({case.category}): label={case.label}, but carryover.trace credited={after_credited}. "
                f"{case.scenario} Not changed in trace.py per instructions; recorded here instead."
            )

        bucket = per_category.setdefault(
            case.category,
            {"category": case.category, "label": case.label, "n": 0, "before_credited": 0, "after_credited": 0},
        )
        bucket["n"] += 1
        bucket["before_credited"] += int(before_credited)
        bucket["after_credited"] += int(after_credited)

        per_case.append(
            {
                **case.to_dict(),
                "before_credited": before_credited,
                "after_credited": after_credited,
                "after_reason": after_lines[0] if after_lines else None,
                "mismatch_vs_label": mismatch,
            }
        )

    summary = {
        "case_count": len(cases),
        "arms": [before.to_dict(), after.to_dict()],
        "per_category": sorted(per_category.values(), key=lambda row: row["category"]),
        "findings": findings,
        "caveats": [
            "All cases are synthetic, generated in Python; none involve a live coding agent or a Meko server.",
            "The 'before' baseline is a simple text/metadata scan defined in this module for comparison; "
            "it is not a real product and is not shipped as a feature.",
            "This measures whether the provenance line in carryover.trace is credited correctly against a "
            "hand-labeled ground truth, not end-to-end agent behavior.",
        ],
    }

    cases_path = out_path / "provenance-cases.json"
    cases_path.write_text(json.dumps([case.to_dict() for case in cases], indent=2) + "\n", encoding="utf-8")

    eval_json_path = out_path / "provenance-eval.json"
    eval_json_path.write_text(
        json.dumps({**summary, "cases": per_case}, indent=2) + "\n",
        encoding="utf-8",
    )

    markdown = render_markdown(summary)
    (out_path / "provenance-eval.md").write_text(markdown, encoding="utf-8")

    summary["markdown"] = markdown
    return summary


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Provenance eval",
        "",
        f"{summary['case_count']} synthetic, labeled cases. Deterministic: re-running "
        "`python -m carryover eval` produces the same numbers.",
        "",
        "## Caveats",
        "",
    ]
    for caveat in summary["caveats"]:
        lines.append(f"- {caveat}")
    lines.extend(["", "## Summary by arm", "", "| arm | credited | false credits | missed true handoffs | precision | recall |", "| --- | --- | --- | --- | --- | --- |"])
    for arm in summary["arms"]:
        lines.append(
            "| {arm} | {credited} | {false_credits} | {missed} | {precision} | {recall} |".format(
                arm=arm["arm"],
                credited=arm["credited"],
                false_credits=arm["false_credits"],
                missed=arm["missed_true_handoffs"],
                precision=_pct(arm["precision"]),
                recall=_pct(arm["recall"]),
            )
        )
    lines.extend(["", "## By category", "", "| category | label | n | before credited | after credited |", "| --- | --- | --- | --- | --- |"])
    for row in summary["per_category"]:
        lines.append(
            "| {category} | {label} | {n} | {before}/{n} | {after}/{n} |".format(
                category=row["category"],
                label=row["label"],
                n=row["n"],
                before=row["before_credited"],
                after=row["after_credited"],
            )
        )
    lines.extend(["", "## Findings", ""])
    if summary["findings"]:
        for finding in summary["findings"]:
            lines.append(f"- {finding}")
    else:
        lines.append("- None: every case's carryover.trace credit matched its ground-truth label.")
    lines.append("")
    return "\n".join(lines)
