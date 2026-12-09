import json
import subprocess
import sys
from pathlib import Path

from carryover.cli import main
from carryover.standards import load_standards
from carryover.stub import OfflineStub

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "demo" / "warehouse"


def test_check_cli_text_and_json(capsys):
    assert main(["check", str(WAREHOUSE)]) == 1
    out = capsys.readouterr().out
    assert "LOB-FIN-01" in out
    assert "stg_shop__orders.sql" in out
    assert "2 violation(s)" in out
    assert main(["check", str(WAREHOUSE), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 2
    assert payload[0]["rule_id"] == "LOB-FIN-01"


def test_module_entrypoint_check():
    proc = subprocess.run(
        [sys.executable, "-m", "carryover", "check", "demo/warehouse"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "LOB-FIN-01" in proc.stdout
    assert "stg_shop__orders.sql" in proc.stdout
    assert "MEKO_TOKEN" not in proc.stdout


def test_stub_commands_not_implemented(capsys):
    assert main(["trace", "--datapack", "carryover-demo"]) == 0
    assert main(["explain", "abc"]) == 0
    assert main(["bench", "--task", "demo/tasks/session2.md"]) == 0
    out = capsys.readouterr().out
    assert out.count("not implemented yet") == 3


def test_cli_init_uses_stub(monkeypatch, capsys):
    stub = OfflineStub()
    monkeypatch.setattr("carryover.cli.MekoClient", lambda *args, **kwargs: stub)
    assert main(["init", "--datapack", "carryover-demo"]) == 0
    assert main(["init", "--datapack", "carryover-demo"]) == 0
    out = capsys.readouterr().out
    assert "carryover-demo" in out
    assert "already_present=10" in out
    assert len(stub.datapacks) == 1


def test_standards_cover_the_checker():
    standards = load_standards(ROOT / "demo" / "standards.json")
    checkable = {item.id: item.check for item in standards if item.check}
    assert checkable == {
        "ORG-SEC-01": "pii_hash",
        "ORG-SQL-02": "no_select_star",
        "LOB-FIN-01": "money_cents",
        "LOB-TIME-01": "timestamps_utc",
        "PRJ-NAME-01": "staging_name",
        "PRJ-TEST-01": "staging_pk_tests",
    }
    unchecked = [item for item in standards if item.check is None]
    assert len(unchecked) >= 3
    assert {item.layer for item in standards} <= {"org", "lob", "project"}


def test_tasks_do_not_leak_the_answer():
    session1 = (ROOT / "demo" / "tasks" / "session1.md").read_text(encoding="utf-8")
    session2 = (ROOT / "demo" / "tasks" / "session2.md").read_text(encoding="utf-8")
    assert "100x" in session1
    assert "stg_shop__orders.sql" in session1
    lowered = session1.lower()
    assert "cents" not in lowered
    assert "numeric" not in lowered
    assert "stg_shop__refunds.sql" in session2
    for word in ("cents", "pii", "utc", "sha256", "numeric"):
        assert word not in session2.lower()


def test_knowledge_corpus_size_and_required_docs():
    knowledge = ROOT / "demo" / "knowledge"
    files = list(knowledge.glob("*.md"))
    chars = sum(len(path.read_text(encoding="utf-8")) for path in files)
    tokens = chars / 4
    assert 25000 <= tokens <= 40000, tokens
    names = {path.name for path in files}
    for required in (
        "data-contract-standard.md",
        "postmortem-2026-10-revenue-100x.md",
        "lineage.md",
        "oncall-runbook.md",
        "dashboard-catalog.md",
    ):
        assert required in names
    assert len([name for name in names if name.startswith("adr-")]) == 12
    postmortem = (knowledge / "postmortem-2026-10-revenue-100x.md").read_text(encoding="utf-8").lower()
    assert "100x" in postmortem
    assert "amount_cents" in postmortem
    assert "adr-0007" in postmortem
    assert "refund" in postmortem
    adr = (knowledge / "adr-0007-money-handling.md").read_text(encoding="utf-8").lower()
    assert "numeric(18,2)" in adr
    assert "float" in adr


def test_orders_fixture_contains_the_bug():
    sql = (WAREHOUSE / "models" / "staging" / "stg_shop__orders.sql").read_text(encoding="utf-8")
    assert "cast(amount_cents as float) as revenue" in sql
    customers = (WAREHOUSE / "models" / "staging" / "stg_shop__customers.sql").read_text(encoding="utf-8")
    assert "email_hash" in customers
    assert "refunds" not in "\n".join(
        path.name for path in (WAREHOUSE / "models" / "staging").glob("*.sql")
    )
