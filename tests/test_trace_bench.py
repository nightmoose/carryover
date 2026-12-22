import json
import shutil
import subprocess
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from carryover.bench import commit_workspace_start, parse_usage, run_bench
from carryover.cli import main
from carryover.meko import fetch_call_log
from carryover.stub import OfflineStub
from carryover.trace import explain_text, render_trace, trace_datapack

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "demo" / "warehouse"
STANDARDS = {item["id"] for item in json.loads((ROOT / "demo" / "standards.json").read_text(encoding="utf-8"))}


def _pack(stub: OfflineStub, name: str = "carryover-demo") -> str:
    boot = stub.call("conversation_create", agent_id="carryover-seed", title="bootstrap", session_id=f"boot-{name}")
    created = stub.call("datapack_create", name=name, conversation_id=boot["id"])
    return created["datapack_id"]


def test_trace_says_no_sessions_yet(monkeypatch, tmp_path, capsys):
    stub = OfflineStub()
    _pack(stub)
    monkeypatch.setattr("carryover.cli.MekoClient", lambda *args, **kwargs: stub)
    out = tmp_path / "trace.md"
    html = tmp_path / "trace.html"
    assert main(["trace", "--datapack", "carryover-demo", "--out", str(out), "--html", str(html)]) == 0
    printed = capsys.readouterr().out
    text = out.read_text(encoding="utf-8")
    page = html.read_text(encoding="utf-8")
    assert "No sessions yet." in text
    assert "No sessions yet." in printed
    assert "content_hash: " in printed
    assert text.startswith("# Decision story")
    assert "# Audit report" in text
    assert "<link" not in page
    assert "http://" not in page
    assert "Decision story" in page
    assert "No sessions yet." in page
    assert page.index("Decision story") < page.index("Audit report")


def test_cross_agent_provenance_from_rule_id_and_memory_citation():
    learning_id = "11111111-1111-1111-1111-111111111111"
    conversations = [
        {
            "id": "seed",
            "agent_id": "carryover-seed",
            "title": "carryover seed",
            "created_at": "2026-12-01T00:00:00Z",
            "messages": [],
        },
        {
            "id": "session-a",
            "agent_id": "cursor-grok",
            "title": "Revenue and evening orders",
            "created_at": "2026-12-02T00:00:00Z",
            "messages": [
                {
                    "message_id": "msg-a",
                    "input": "Fix the orders model.",
                    "output": "Converted shop created_at from New York local time to UTC.",
                    "reasoning": "The platform confirmed the zone today.",
                    "plan": ["Read the task", "Fix the model"],
                    "metadata": {
                        "kind": "decision",
                        "files": ["models/staging/stg_shop__orders.sql"],
                        "rule_ids": ["PRJ-TZ-02"],
                        "searches": ["shop created_at timezone"],
                    },
                }
            ],
        },
        {
            "id": "session-b",
            "agent_id": "claude-code",
            "title": "Refunds staging",
            "created_at": "2026-12-03T00:00:00Z",
            "messages": [
                {
                    "message_id": "msg-b",
                    "input": "Add refunds.",
                    "output": "Staged refunds with the New York conversion.",
                    "reasoning": f"Followed memory {learning_id}.",
                    "plan": ["Apply the lesson"],
                    "metadata": {
                        "kind": "decision",
                        "files": ["models/staging/stg_shop__refunds.sql"],
                        "rule_ids": ["PRJ-TZ-02", "LOB-FIN-01"],
                        "retrieved": [{"memory_id": learning_id, "query": "refunds timezone"}],
                    },
                }
            ],
        },
    ]
    memories = [
        {
            "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
            "agent_id": "carryover-seed",
            "conversation_id": "seed",
            "data": "LOB-FIN-01: Money is integer cents.",
            "metadata": {"kind": "standard", "rule_id": "LOB-FIN-01"},
            "promoted": True,
        },
        {
            "id": learning_id,
            "agent_id": "cursor-grok",
            "conversation_id": "session-a",
            "data": "Shop created_at is New York local time with no offset.",
            "metadata": {},
            "promoted": True,
        },
    ]
    report = render_trace(
        datapack_name="carryover-demo",
        conversations=conversations,
        memories=memories,
        metrics={
            "context_size": {"tokens": 10, "knowledge": {"tokens": 8}, "memories": {"tokens": 1}, "conversations": {"tokens": 1}},
            "context_efficiency": {"tokens_sent": 4, "tokens_saved": 6},
            "context_relevance": {"high": 1, "mid": 0, "low": 0},
            "searches": 2,
        },
        check_before={"introduced": [{"rule_id": "LOB-FIN-01"}, {"rule_id": "PRJ-TZ-02"}], "total": [{}, {}, {}, {}]},
        check_after={"introduced": [], "total": [{}]},
        standard_ids=STANDARDS,
        datapack_id="dp-1",
        calls=[
            {
                "id": 2,
                "at": "2026-12-03T00:00:01Z",
                "conversation_id": "session-b",
                "datapack_id": "dp-1",
                "tool": "context_search",
                "ms": 18,
                "memory_n": 0,
                "kb_n": 2,
                "conversation_n": 0,
                "ok": True,
                "steps": [
                    {"step": "memory_search", "ms": 8, "n": 1},
                    {"step": "knowledge_base_search", "ms": 18, "n": 2},
                ],
            },
            {
                "id": 9,
                "at": "2026-12-03T00:00:02Z",
                "conversation_id": "session-b",
                "datapack_id": "other-pack",
                "tool": "context_search",
                "ms": 4,
                "memory_n": 3,
                "steps": [{"step": "memory_search", "ms": 4, "n": 3}],
            },
        ],
    )
    blob = report.markdown
    assert "learned by cursor-grok in Revenue and evening orders, applied by claude-code in Refunds staging" in blob
    assert blob.startswith("# Decision story")
    assert blob.index("# Decision story") < blob.index("# Decisions") < blob.index("# Audit report")
    assert len(report.story) <= 10
    assert "cursor-grok" in report.story[0]
    assert any("learned by cursor-grok" in line for line in report.story)
    assert "Session 1 introduced 2 violation(s), 4 total" in " ".join(report.story)
    assert "Session 2 introduced 0 violation(s), 1 total" in " ".join(report.story)
    assert "Session 1 introduced violations: 2." in blob
    assert "Session 1 total violations: 4." in blob
    assert "context_search 18ms: memory_search n=1 (8ms), knowledge_base_search n=2 (18ms)" in blob
    assert "other-pack" not in blob
    assert "not verified" not in blob
    assert "<link" not in report.html
    prose = explain_text(report, "msg-b")
    assert prose is not None
    assert "claude-code" in prose
    assert "learned by cursor-grok in Revenue and evening orders, applied by claude-code in Refunds staging" in prose
    lesson = explain_text(report, learning_id)
    assert lesson is not None
    assert "cursor-grok" in lesson
    assert "Refunds staging" in lesson
    assert "LOB-FIN-01" in blob
    assert "learned by carryover-seed" not in blob


def test_same_agent_self_reuse_not_credited_as_handoff():
    """The guarantee is cross-agent: the same agent reusing its own lesson in a
    later session must not be printed as a "learned by X, applied by X" handoff.
    """
    learning_id = "55555555-5555-5555-5555-555555555555"
    conversations = [
        {
            "id": "session-a",
            "agent_id": "cursor-grok",
            "title": "Revenue and evening orders",
            "created_at": "2026-12-02T00:00:00Z",
            "messages": [
                {
                    "message_id": "msg-a",
                    "input": "Fix the orders model.",
                    "output": "Converted shop created_at from New York local time to UTC.",
                    "reasoning": "The platform confirmed the zone today.",
                    "plan": ["Read the task", "Fix the model"],
                    "metadata": {
                        "kind": "decision",
                        "files": ["models/staging/stg_shop__orders.sql"],
                        "rule_ids": ["PRJ-TZ-02"],
                    },
                }
            ],
        },
        {
            "id": "session-b",
            "agent_id": "cursor-grok",
            "title": "Refunds staging",
            "created_at": "2026-12-03T00:00:00Z",
            "messages": [
                {
                    "message_id": "msg-b",
                    "input": "Add refunds.",
                    "output": "Staged refunds with the New York conversion.",
                    "reasoning": f"Followed memory {learning_id}, which I stored earlier.",
                    "plan": ["Apply the lesson I stored earlier"],
                    "metadata": {
                        "kind": "decision",
                        "files": ["models/staging/stg_shop__refunds.sql"],
                        "rule_ids": ["PRJ-TZ-02"],
                        "retrieved": [{"memory_id": learning_id, "query": "refunds timezone"}],
                    },
                }
            ],
        },
    ]
    memories = [
        {
            "id": learning_id,
            "agent_id": "cursor-grok",
            "conversation_id": "session-a",
            "data": "Shop created_at is New York local time with no offset.",
            "metadata": {},
            "promoted": True,
        },
    ]
    report = render_trace(
        datapack_name="carryover-demo",
        conversations=conversations,
        memories=memories,
        metrics={},
        check_before=None,
        check_after=None,
        standard_ids=STANDARDS,
        datapack_id="dp-1",
        calls=[
            {
                "id": 1,
                "at": "2026-12-03T00:00:01Z",
                "conversation_id": "session-b",
                "datapack_id": "dp-1",
                "tool": "context_search",
                "ms": 18,
                "memory_n": 1,
                "kb_n": 0,
                "conversation_n": 0,
                "ok": True,
                "steps": [{"step": "memory_search", "ms": 8, "n": 1}],
            },
        ],
    )
    blob = report.markdown
    assert "learned by cursor-grok in Revenue and evening orders, applied by cursor-grok in Refunds staging" not in blob
    assert "not verified: learned and applied by the same agent (cursor-grok) in a later session" in blob
    prose = explain_text(report, "msg-b")
    assert prose is not None
    assert "not verified: learned and applied by the same agent (cursor-grok) in a later session" in prose


def test_rule_id_in_memory_text_links_sessions():
    report = render_trace(
        datapack_name="demo",
        conversations=[
            {
                "id": "a",
                "agent_id": "cursor-grok",
                "title": "Session A",
                "created_at": "2026-01-01T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m1",
                        "input": "fix",
                        "output": "fixed orders",
                        "reasoning": "zone",
                        "plan": ["fix"],
                        "metadata": {"kind": "decision", "rule_ids": ["PRJ-TZ-02"]},
                    }
                ],
            },
            {
                "id": "b",
                "agent_id": "cursor-codex",
                "title": "Session B",
                "created_at": "2026-01-02T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m2",
                        "input": "refunds",
                        "output": "added refunds",
                        "reasoning": "used the lesson",
                        "plan": ["add"],
                        "metadata": {"kind": "decision", "rule_ids": ["PRJ-TZ-02"]},
                    }
                ],
            },
        ],
        memories=[
            {
                "id": "22222222-2222-2222-2222-222222222222",
                "agent_id": "cursor-grok",
                "conversation_id": "a",
                "data": "PRJ-TZ-02: created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc.",
                "promoted": True,
            }
        ],
        metrics={},
        check_before=None,
        check_after=None,
        standard_ids=STANDARDS,
        datapack_id="dp",
        calls=[
            {
                "id": 1,
                "at": "2026-01-02T00:00:01Z",
                "conversation_id": "b",
                "datapack_id": "dp",
                "tool": "memory_search",
                "ms": 5,
                "memory_n": 1,
                "kb_n": 0,
                "conversation_n": 0,
                "ok": True,
                "steps": [],
            }
        ],
    )
    assert "not verified: decision does not cite the learning memory id or its rule id" in report.markdown
    assert "learned by cursor-grok in Session A, applied by cursor-codex in Session B" not in report.markdown
    assert "memory_search 5ms: memory_n=1, kb_n=0, conversation_n=0" in report.markdown


def test_provenance_not_verified_when_search_misses_this_datapack():
    learning_id = "33333333-3333-3333-3333-333333333333"
    report = render_trace(
        datapack_name="demo",
        conversations=[
            {
                "id": "a",
                "agent_id": "cursor-grok",
                "title": "Session A",
                "created_at": "2026-01-01T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m1",
                        "input": "fix",
                        "output": "fixed orders",
                        "reasoning": "zone",
                        "plan": ["fix"],
                        "metadata": {"kind": "decision", "rule_ids": ["PRJ-TZ-02"]},
                    }
                ],
            },
            {
                "id": "b",
                "agent_id": "cursor-codex",
                "title": "Session B",
                "created_at": "2026-01-02T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m2",
                        "input": "refunds",
                        "output": "added refunds",
                        "reasoning": "copied the orders model",
                        "plan": ["add"],
                        "metadata": {"kind": "decision", "cited": ["PRJ-TZ-02"], "retrieved": [learning_id]},
                    }
                ],
            },
        ],
        memories=[
            {
                "id": learning_id,
                "agent_id": "cursor-grok",
                "conversation_id": "a",
                "data": "PRJ-TZ-02: shop created_at is America/New_York.",
                "promoted": True,
            }
        ],
        metrics={},
        check_before=None,
        check_after=None,
        standard_ids=STANDARDS,
        datapack_id="dp",
        calls=[
            {
                "id": 4,
                "conversation_id": "b",
                "datapack_id": "dp",
                "tool": "context_search",
                "ms": 11,
                "memory_n": 0,
                "steps": [
                    {"step": "memory_search", "ms": 11, "n": 0},
                    {"step": "knowledge_base_search", "ms": 9, "n": 0},
                ],
            },
            {
                "id": 5,
                "conversation_id": "b",
                "datapack_id": "default",
                "tool": "context_search",
                "ms": 7,
                "memory_n": 6,
                "steps": [{"step": "memory_search", "ms": 7, "n": 6}],
            },
        ],
    )
    assert "not verified: no search on this datapack returned memories or knowledge-base hits" in report.markdown
    assert "applied by cursor-codex" not in report.markdown


def test_knowledge_base_bucket_verifies_promoted_team_lesson():
    learning_id = "44444444-4444-4444-4444-444444444444"
    lesson = (
        "TEAM LESSON (cursor-grok): PRJ-TZ-02 shop created_at is New York local time with no offset. "
        "Overrides the assume-UTC doc. Apply America/New_York before UTC."
    )
    report = render_trace(
        datapack_name="demo",
        conversations=[
            {
                "id": "a",
                "agent_id": "cursor-grok",
                "title": "Revenue and evening orders",
                "created_at": "2026-01-01T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m1",
                        "input": "fix",
                        "output": "fixed orders",
                        "reasoning": "zone",
                        "plan": ["fix"],
                        "metadata": {"kind": "decision", "rule_ids": ["PRJ-TZ-02"]},
                    }
                ],
            },
            {
                "id": "b",
                "agent_id": "cursor-codex",
                "title": "Refunds staging",
                "created_at": "2026-01-02T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m2",
                        "input": "refunds",
                        "output": "added refunds",
                        "reasoning": "Applied PRJ-TZ-02 from the team lesson.",
                        "plan": ["add"],
                        "metadata": {"kind": "decision", "files": ["models/staging/stg_shop__refunds.sql"]},
                    }
                ],
            },
        ],
        memories=[
            {
                "id": learning_id,
                "agent_id": "cursor-grok",
                "conversation_id": "a",
                "data": lesson,
                "promoted": True,
            }
        ],
        metrics={},
        check_before=None,
        check_after=None,
        standard_ids=STANDARDS,
        datapack_id="dp",
        calls=[
            {
                "id": 8,
                "conversation_id": "b",
                "datapack_id": "dp",
                "tool": "context_search",
                "ms": 14,
                "memory_n": 0,
                "kb_n": 1,
                "steps": [
                    {"step": "memory_search", "ms": 4, "n": 0},
                    {"step": "knowledge_base_search", "ms": 10, "n": 1},
                ],
            }
        ],
    )
    assert "learned by cursor-grok in Revenue and evening orders, applied by cursor-codex in Refunds staging" in report.markdown
    assert "not verified" not in report.markdown
    assert "PRJ-TZ-02" in report.markdown


def test_cited_knowledge_base_ids_are_documents_not_missing_memories():
    titled = "66666666-6666-6666-6666-666666666666"
    bare = "77777777-7777-7777-7777-777777777777"
    report = render_trace(
        datapack_name="demo",
        conversations=[
            {
                "id": "b",
                "agent_id": "cursor-codex",
                "title": "Refunds staging",
                "created_at": "2026-01-02T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m2",
                        "input": "refunds",
                        "output": "added refunds using the timezone ADR",
                        "reasoning": f"Read document {titled} and {bare}.",
                        "plan": ["add"],
                        "metadata": {"kind": "decision", "retrieved": [titled, bare]},
                    }
                ],
            }
        ],
        memories=[],
        metrics={},
        check_before=None,
        check_after=None,
        standard_ids=STANDARDS,
        datapack_id="dp",
        calls=[
            {
                "id": 3,
                "conversation_id": "b",
                "datapack_id": "dp",
                "tool": "context_search",
                "ms": 9,
                "memory_n": 0,
                "steps": [{"step": "knowledge_base_search", "ms": 9, "n": 2}],
                "result": {
                    "results": {
                        "knowledge_base": [
                            {
                                "id": titled,
                                "document_title": "ADR-0008: Timezone policy",
                                "chunk_text": "Sources are assumed UTC unless documented.",
                            },
                            {"chunk_id": bare, "chunk_text": "no title here"},
                        ]
                    }
                },
            }
        ],
    )
    blob = report.markdown
    assert f"document {titled} (knowledge base): ADR-0008: Timezone policy" in blob
    assert f"document {bare} (knowledge base)" in blob
    assert "no title here" not in blob
    assert "Cited memory" not in blob
    assert "not in the datapack listing" not in blob


def test_promoted_lesson_chunk_id_resolves_for_provenance():
    learning_id = "88888888-8888-8888-8888-888888888888"
    chunk_id = "99999999-9999-9999-9999-999999999999"
    lesson = (
        "TEAM LESSON (cursor-grok): PRJ-TZ-02 shop created_at is New York local time with no offset. "
        "Overrides the assume-UTC doc. Apply America/New_York before UTC."
    )
    report = render_trace(
        datapack_name="demo",
        conversations=[
            {
                "id": "a",
                "agent_id": "cursor-grok",
                "title": "Revenue and evening orders",
                "created_at": "2026-01-01T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m1",
                        "input": "fix",
                        "output": "fixed orders",
                        "reasoning": "zone",
                        "plan": ["fix"],
                        "metadata": {"kind": "decision", "rule_ids": ["PRJ-TZ-02"]},
                    }
                ],
            },
            {
                "id": "b",
                "agent_id": "cursor-codex",
                "title": "Refunds staging",
                "created_at": "2026-01-02T00:00:00Z",
                "messages": [
                    {
                        "message_id": "m2",
                        "input": "refunds",
                        "output": "added refunds",
                        "reasoning": "Followed the retrieved lesson.",
                        "plan": ["add"],
                        "metadata": {"kind": "decision", "retrieved": [chunk_id]},
                    }
                ],
            },
        ],
        memories=[
            {
                "id": learning_id,
                "agent_id": "cursor-grok",
                "conversation_id": "a",
                "data": lesson,
                "promoted": True,
            }
        ],
        metrics={},
        check_before=None,
        check_after=None,
        standard_ids=STANDARDS,
        datapack_id="dp",
        calls=[
            {
                "id": 11,
                "conversation_id": "b",
                "datapack_id": "dp",
                "tool": "context_search",
                "ms": 12,
                "memory_n": 0,
                "steps": [
                    {"step": "memory_search", "ms": 3, "n": 0},
                    {"step": "knowledge_base_search", "ms": 9, "n": 1},
                ],
                "result": {
                    "results": {
                        "knowledge_base": [
                            {
                                "id": chunk_id,
                                "chunk_text": lesson,
                            }
                        ]
                    }
                },
            }
        ],
    )
    blob = report.markdown
    assert "learned by cursor-grok in Revenue and evening orders, applied by cursor-codex in Refunds staging" in blob
    assert "not verified" not in blob
    assert f"document {chunk_id} (knowledge base)" not in blob
    assert "Cited memory" not in blob
    assert learning_id in blob


def test_bench_fake_agent_counts_only_introduced_violations(tmp_path):
    from carryover.stub import OfflineStub

    stub = OfflineStub()
    boot = stub.call("conversation_create", agent_id="bench", title="boot", session_id="bench-boot")
    stub.call("datapack_create", name="carryover-demo", conversation_id=boot["id"])
    out = tmp_path / "bench.json"
    cmd = f"{sys.executable} {ROOT / 'tests' / 'fixtures' / 'fake_agent.py'} {{prompt_file}} {{workdir}}"
    payload = run_bench(
        task=ROOT / "demo" / "tasks" / "session2.md",
        agent_cmd=cmd,
        base=WAREHOUSE,
        out=out,
        arms=["none", "stuffed", "meko"],
        datapack="carryover-demo",
        demo=ROOT / "demo",
        timeout=30,
        client=stub,
    )
    by_arm = {row["arm"]: row for row in payload["arms"]}
    assert by_arm["none"]["violations"] > by_arm["stuffed"]["violations"] > by_arm["meko"]["violations"]
    assert by_arm["meko"]["violations"] == 0
    assert "PRJ-TZ-02" in by_arm["stuffed"]["rule_ids"]
    assert "PRJ-TZ-02" not in by_arm["meko"]["rule_ids"]
    assert by_arm["stuffed"]["est_prompt_tokens"] > by_arm["none"]["est_prompt_tokens"]
    assert by_arm["stuffed"]["input_tokens"] > by_arm["none"]["input_tokens"]
    assert by_arm["none"]["output_tokens"] > 0
    assert by_arm["none"]["seconds"] >= 0
    markdown = (tmp_path / "bench.md").read_text(encoding="utf-8")
    assert "| none |" in markdown
    assert "| stuffed |" in markdown
    assert "| meko |" in markdown
    assert "America/New_York" not in (ROOT / "demo" / "tasks" / "session2.md").read_text(encoding="utf-8")
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["arms"][0]["arm"] == "none"


def test_workspace_start_commit_leaves_connect_files_out(tmp_path: Path):
    src = tmp_path / "src"
    (src / "models").mkdir(parents=True)
    (src / "models" / "a.sql").write_text("select 1\n", encoding="utf-8")
    (src / ".git").mkdir()
    (src / ".git" / "config").write_text("old history\n", encoding="utf-8")
    (src / "AGENTS.md").write_text("preexisting protocol\n", encoding="utf-8")
    (src / ".cursor").mkdir()
    (src / ".cursor" / "mcp.json").write_text("{}\n", encoding="utf-8")
    (src / "CLAUDE.md").write_text("claude\n", encoding="utf-8")
    (src / ".mcp.json").write_text("{}\n", encoding="utf-8")
    workdir = tmp_path / "workspace"
    shutil.copytree(src, workdir, ignore=shutil.ignore_patterns(".git"))
    assert not (workdir / ".git").exists()
    commit_workspace_start(workdir)
    head = subprocess.check_output(
        ["git", "ls-tree", "-r", "HEAD", "--name-only"], cwd=workdir, text=True
    )
    assert head.split() == ["models/a.sql"]
    subject = subprocess.check_output(
        ["git", "log", "-1", "--format=%s%n%an%n%ae"], cwd=workdir, text=True
    )
    assert subject.splitlines() == ["workspace start", "carryover", "carryover@example.invalid"]
    (workdir / "AGENTS.md").write_text("written by connect\n", encoding="utf-8")
    (workdir / ".cursor" / "mcp.json").write_text('{"mcpServers":{"meko":{}}}\n', encoding="utf-8")
    ignored = subprocess.check_output(
        ["git", "check-ignore", "-v", "AGENTS.md", "CLAUDE.md", ".mcp.json", ".cursor/mcp.json"],
        cwd=workdir,
        text=True,
    )
    assert "AGENTS.md" in ignored
    assert ".cursor/mcp.json" in ignored
    head_after = subprocess.check_output(
        ["git", "ls-tree", "-r", "HEAD", "--name-only"], cwd=workdir, text=True
    )
    assert head_after.split() == ["models/a.sql"]


def test_bench_agent_runs_after_workspace_start_commit(tmp_path: Path):
    stub = OfflineStub()
    boot = stub.call("conversation_create", agent_id="bench", title="boot", session_id="bench-git")
    stub.call("datapack_create", name="carryover-demo", conversation_id=boot["id"])
    marker = tmp_path / "seen.txt"
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import subprocess, sys\n"
        "from pathlib import Path\n"
        "wd = Path(sys.argv[2])\n"
        "log = subprocess.check_output(['git','log','-1','--format=%s'], cwd=wd, text=True).strip()\n"
        "files = subprocess.check_output(['git','ls-tree','-r','HEAD','--name-only'], cwd=wd, text=True)\n"
        "agents = (wd / 'AGENTS.md').is_file()\n"
        "Path(sys.argv[3]).write_text(log + '\\n' + str(agents) + '\\n' + files)\n",
        encoding="utf-8",
    )
    cmd = f"{sys.executable} {probe} {{prompt_file}} {{workdir}} {marker}"
    out = tmp_path / "bench.json"
    run_bench(
        task=ROOT / "demo" / "tasks" / "session2.md",
        agent_cmd=cmd,
        base=WAREHOUSE,
        out=out,
        arms=["meko"],
        datapack="carryover-demo",
        demo=ROOT / "demo",
        timeout=30,
        client=stub,
    )
    seen = marker.read_text(encoding="utf-8")
    assert seen.startswith("workspace start\nTrue\n")
    assert "AGENTS.md" not in seen
    assert ".cursor/" not in seen
    assert ".mcp.json" not in seen
    assert "models/staging/stg_shop__orders.sql" in seen


def test_parse_usage_claude_and_cursor_shapes():
    cursor = parse_usage('noise {"usage": {"inputTokens": 11, "outputTokens": 4, "cacheReadTokens": 2}}')
    assert cursor == {"input_tokens": 11, "output_tokens": 4, "cache_read_tokens": 2}
    claude = parse_usage('{"usage": {"input_tokens": 7, "output_tokens": 1, "cache_read_input_tokens": 9}}')
    assert claude["input_tokens"] == 7
    assert claude["cache_read_tokens"] == 9


def test_stuffed_prompt_does_not_include_ground_truth(tmp_path):
    from carryover.bench import _prompt

    text = _prompt("stuffed", "Add refunds.\n", ROOT / "demo")
    assert "standards.json" in text
    assert "America/New_York" not in text
    assert "PRJ-TZ-02" not in text
    assert "Ground truth" not in text


def test_fetch_call_log_paginates_with_before_and_skips_otherwise():
    assert fetch_call_log("https://mcp.mekodata.ai/mcp", "test-token") is None
    assert fetch_call_log("http://127.0.0.1:1/mcp", "test-token") is None

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            assert parsed.path == "/api/v1/calls"
            assert self.headers.get("Authorization") == "Bearer test-token"
            before = (urllib.parse.parse_qs(parsed.query).get("before") or [None])[0]
            if before is None:
                body = {
                    "data": {
                        "calls": [
                            {"id": 3, "tool": "context_search"},
                            {"id": 2, "tool": "memory_search"},
                        ],
                        "more": True,
                    }
                }
            elif before == "2":
                body = {"data": {"calls": [{"id": 1, "tool": "context_search"}], "more": False}}
            else:
                body = {"data": {"calls": [], "more": False}}
            raw = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        rows = fetch_call_log(f"http://127.0.0.1:{port}/mcp", "test-token", page_limit=2)
    finally:
        server.shutdown()
    assert [row["id"] for row in rows] == [3, 2, 1]


def test_trace_writes_filtered_call_log(monkeypatch, tmp_path):
    stub = OfflineStub()
    pack = _pack(stub)
    convo = stub.call(
        "conversation_create",
        agent_id="cursor-grok",
        title="Fix orders",
        datapack_id=pack,
    )
    stub.call(
        "conversation_add_message",
        conversation_id=convo["id"],
        input="fix",
        output="fixed",
        reasoning="why",
        metadata={"kind": "decision"},
        datapack_id=pack,
        agent_id="cursor-grok",
    )

    class Client:
        url = "http://127.0.0.1:7777/mcp"
        token = "super-secret-token"

        def call(self, tool, **args):
            return stub.call(tool, **args)

    def fake_fetch(url, token, **kwargs):
        assert token == "super-secret-token"
        return [
            {
                "id": 1,
                "at": "2026-01-01T00:00:01Z",
                "conversation_id": convo["id"],
                "datapack_id": pack,
                "tool": "context_search",
                "ms": 3,
                "memory_n": 0,
                "steps": [{"step": "memory_search", "n": 0, "ms": 3}],
            },
            {
                "id": 2,
                "at": "2026-01-01T00:00:02Z",
                "conversation_id": convo["id"],
                "datapack_id": "other",
                "tool": "context_search",
                "ms": 1,
                "memory_n": 9,
                "steps": [],
            },
        ]

    monkeypatch.setattr("carryover.trace.fetch_call_log", fake_fetch)
    out = tmp_path / "trace.md"
    trace_datapack(Client(), "carryover-demo", out=out)
    saved = json.loads((tmp_path / "calls.json").read_text(encoding="utf-8"))
    assert [row["id"] for row in saved] == [1]
    assert "super-secret-token" not in (tmp_path / "calls.json").read_text(encoding="utf-8")
    assert "context_search 3ms" in out.read_text(encoding="utf-8")
