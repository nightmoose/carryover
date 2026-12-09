import ast
import json
from pathlib import Path

import pytest

from carryover.connect import connect
from carryover.seed import init_datapack
from carryover.stub import OfflineStub, _score

ROOT = Path(__file__).resolve().parents[1]


def test_score_is_between_zero_and_one():
    assert _score("money cents", "nope") == 0
    assert 0 < _score("integer cents numeric", "integer cents become numeric dollars") <= 1
    assert _score("", "anything") == 0


def test_stub_promoted_memory_moves_to_knowledge():
    stub = OfflineStub()
    convo = stub.call("conversation_create", agent_id="carryover-seed", title="t", session_id="s")
    created = stub.call("datapack_create", name="pack-one", conversation_id=convo["id"])
    datapack_id = created["datapack_id"]
    added = stub.call(
        "memory_add",
        text="ORG-SEC-01: hash PII",
        conversation_id=convo["id"],
        datapack_id=datapack_id,
        agent_id="carryover-seed",
        metadata=json.dumps({"rule_id": "ORG-SEC-01", "kind": "standard"}),
    )
    memory_id = added["results"][0]["id"]
    private = stub.call(
        "memory_search",
        query="PII hash",
        conversation_id=convo["id"],
        datapack_id=datapack_id,
    )
    assert private["results"]
    assert 0 < private["results"][0]["score"] <= 1
    stub.call(
        "memory_promote",
        conversation_id=convo["id"],
        datapack_id=datapack_id,
        agent_id="carryover-seed",
        memory_ids=[memory_id],
    )
    after = stub.call(
        "memory_search",
        query="PII hash",
        conversation_id=convo["id"],
        datapack_id=datapack_id,
    )
    assert after["results"] == []
    promoted = stub.call(
        "memory_get_all",
        conversation_id=convo["id"],
        datapack_id=datapack_id,
        promoted=True,
    )
    assert promoted["promoted_memories"][0]["id"] == memory_id
    context = stub.call(
        "context_search",
        query="PII hash",
        conversation_id=convo["id"],
        datapack_id=datapack_id,
    )
    assert context["results"]["knowledge_base"]
    assert context["results"]["memory"] == []


def _small_demo(tmp_path: Path) -> Path:
    demo = tmp_path / "demo"
    (demo / "knowledge").mkdir(parents=True)
    (demo / "knowledge" / "one.md").write_text("# One\n\nMoney is integer cents.\n", encoding="utf-8")
    (demo / "knowledge" / "two.md").write_text("# Two\n\nHash email.\n", encoding="utf-8")
    (demo / "standards.json").write_text(
        json.dumps(
            [
                {
                    "id": "ORG-SEC-01",
                    "layer": "org",
                    "title": "Hash PII",
                    "text": "Hash email.",
                    "check": "pii_hash",
                },
                {
                    "id": "LOB-FIN-01",
                    "layer": "lob",
                    "title": "Money",
                    "text": "Use numeric cents conversion.",
                    "check": "money_cents",
                },
            ]
        ),
        encoding="utf-8",
    )
    return demo


def test_init_is_idempotent_against_stub(tmp_path: Path, capsys):
    stub = OfflineStub()
    stub.force_indexing_once = True
    demo = _small_demo(tmp_path)
    first = init_datapack(stub, "carryover-demo", demo=demo, poll_interval=0)
    assert first.created is True
    assert first.uploaded == 2
    assert first.skipped == 0
    assert first.added == 2
    assert first.promoted == 2
    assert first.present == 0
    assert len(stub.datapacks) == 1
    second = init_datapack(stub, "carryover-demo", demo=demo, poll_interval=0)
    assert second.created is False
    assert second.uploaded == 0
    assert second.skipped == 2
    assert second.added == 0
    assert second.promoted == 0
    assert second.present == 2
    assert len(stub.datapacks) == 1
    out = capsys.readouterr().out
    assert "already_present=2" in out
    assert "skipped=2" in out


def test_init_idempotent_when_get_all_omits_metadata(tmp_path: Path):
    stub = OfflineStub()
    demo = _small_demo(tmp_path)
    init_datapack(stub, "pack", demo=demo, poll_interval=0)
    for record in stub.memories.values():
        record["metadata"] = {}
    again = init_datapack(stub, "pack", demo=demo, poll_interval=0)
    assert again.added == 0
    assert again.present == 2
    assert len(stub.memories) == 2


def test_init_promotes_existing_unpromoted_memory(tmp_path: Path):
    stub = OfflineStub()
    demo = _small_demo(tmp_path)
    init_datapack(stub, "pack", demo=demo, poll_interval=0)
    for record in stub.memories.values():
        record["promoted"] = False
    again = init_datapack(stub, "pack", demo=demo, poll_interval=0)
    assert again.added == 0
    assert again.promoted == 2
    assert all(record["promoted"] for record in stub.memories.values())


def test_init_real_demo_corpus_against_stub():
    stub = OfflineStub()
    first = init_datapack(stub, "carryover-demo", demo=ROOT / "demo", poll_interval=0)
    assert first.uploaded == len(list((ROOT / "demo" / "knowledge").glob("*.md")))
    assert first.added == 10
    second = init_datapack(stub, "carryover-demo", demo=ROOT / "demo", poll_interval=0)
    assert second.skipped == first.uploaded
    assert second.present == 10
    assert second.added == 0


def _stub_datapack(name: str = "carryover-demo") -> tuple[OfflineStub, str]:
    stub = OfflineStub()
    boot = stub.call(
        "conversation_create",
        agent_id="carryover-seed",
        title="boot",
        session_id=f"boot-{name}",
    )
    created = stub.call("datapack_create", name=name, conversation_id=boot["id"])
    return stub, created["datapack_id"]


def test_connect_cursor_claude_and_codex(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("MEKO_TOKEN", "mko_tkn_SUPERSECRET")
    monkeypatch.setenv("MEKO_URL", "http://127.0.0.1:7777/mcp")
    stub, datapack_id = _stub_datapack()
    cursor = tmp_path / "cursor"
    claude = tmp_path / "claude"
    codex = tmp_path / "codex"
    for path in (cursor, claude, codex):
        path.mkdir()
    cursor_out = connect("cursor", cursor, "carryover-demo", agent_id="cursor-grok", client=stub)
    claude_out = connect("claude", claude, "carryover-demo", agent_id="claude-code", client=stub)
    codex_out = connect("codex", codex, "carryover-demo", client=stub)
    cursor_cfg = json.loads((cursor / ".cursor" / "mcp.json").read_text(encoding="utf-8"))
    assert cursor_cfg == {
        "mcpServers": {
            "meko": {
                "url": "http://127.0.0.1:7777/mcp",
                "headers": {
                    "Authorization": "Bearer ${env:MEKO_TOKEN}",
                    "User-Agent": "carryover/0.1",
                },
            }
        }
    }
    claude_cfg = json.loads((claude / ".mcp.json").read_text(encoding="utf-8"))
    assert claude_cfg["mcpServers"]["meko"]["type"] == "http"
    assert claude_cfg["mcpServers"]["meko"]["headers"]["Authorization"] == "Bearer ${MEKO_TOKEN}"
    protocol = (cursor / "AGENTS.md").read_text(encoding="utf-8")
    assert "carryover-demo" in protocol
    assert datapack_id in protocol
    assert f"datapack_id={datapack_id}" in protocol
    assert "cursor-grok" in protocol
    assert 'server named "meko"' in protocol
    assert "If you cannot see the meko tools, stop and say so instead of working around it" in protocol
    assert "Never write scripts" in protocol
    assert "carryover CLI" in protocol
    assert "curl" in protocol
    assert "context_search" in protocol
    assert "TEAM LESSON (cursor-grok):" in protocol
    assert "what it overrides" in protocol
    assert "all shop.* timestamp columns" in protocol
    assert "PRJ-<TOPIC>-NN" in protocol
    assert "exact corrected SQL expression to copy" in protocol
    assert (
        "After reading TEAM LESSON results, restate in your decision reasoning "
        "each lesson you are applying and the exact SQL you copied from it."
    ) in protocol
    assert "shop created_at" in protocol
    assert "shop amounts" in protocol
    assert "overrides them when they conflict" in protocol
    assert "memory_promote" in protocol
    assert "artifact_put" in protocol
    assert '"retrieved"' in protocol
    assert '"cited"' in protocol
    assert "{datapack}" not in protocol
    assert "{datapack_id}" not in protocol
    assert (claude / "CLAUDE.md").is_file()
    assert not (claude / "AGENTS.md").exists()
    assert (codex / "AGENTS.md").is_file()
    assert not (codex / ".mcp.json").exists()
    assert "mcp_servers.meko" in codex_out
    assert "${MEKO_TOKEN}" in codex_out
    for text in (cursor_out, claude_out, codex_out, protocol, json.dumps(cursor_cfg), json.dumps(claude_cfg)):
        assert "SUPERSECRET" not in text
    again = connect("cursor", cursor, "carryover-demo", agent_id="cursor-grok", client=stub)
    assert "wrote" in again
    assert json.loads((cursor / ".cursor" / "mcp.json").read_text(encoding="utf-8")) == cursor_cfg


def test_connect_merges_existing_mcp_servers(tmp_path: Path):
    repo = tmp_path / "repo"
    (repo / ".cursor").mkdir(parents=True)
    (repo / ".cursor" / "mcp.json").write_text(
        json.dumps({"mcpServers": {"other": {"url": "http://example"}}}),
        encoding="utf-8",
    )
    stub, _datapack_id = _stub_datapack()
    connect("cursor", repo, "carryover-demo", client=stub)
    data = json.loads((repo / ".cursor" / "mcp.json").read_text(encoding="utf-8"))
    assert data["mcpServers"]["other"]["url"] == "http://example"
    assert "meko" in data["mcpServers"]


def test_connect_unknown_datapack_raises(tmp_path: Path):
    stub = OfflineStub()
    repo = tmp_path / "repo"
    repo.mkdir()
    with pytest.raises(Exception, match="not found"):
        connect("cursor", repo, "missing-pack", client=stub)


def test_runtime_modules_do_not_import_stub():
    package = ROOT / "carryover"
    for path in package.glob("*.py"):
        if path.name == "stub.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert all(alias.name != "carryover.stub" for alias in node.names)
            if isinstance(node, ast.ImportFrom):
                assert node.module != "carryover.stub"


def test_stub_artifact_roundtrip():
    stub = OfflineStub()
    convo = stub.call("conversation_create", agent_id="a", title="t")
    pack = stub.call("datapack_create", name="arts", conversation_id=convo["id"])
    import base64

    put = stub.call(
        "artifact_put",
        filename="a.md",
        content_base64=base64.b64encode(b"hello").decode(),
        content_type="text/markdown",
        conversation_id=convo["id"],
        datapack_id=pack["datapack_id"],
    )
    got = stub.call(
        "artifact_get",
        content_hash=put["content_hash"],
        conversation_id=convo["id"],
    )
    assert got["content_base64"] == base64.b64encode(b"hello").decode()


def test_conversation_requires_id_like_meko():
    stub = OfflineStub()
    with pytest.raises(Exception):
        stub.call("datapack_list", query="x")
