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
    assert "PRJ-TZ-02" in out
    assert "stg_shop__orders.sql" in out
    assert "4 violation(s)" in out
    assert main(["check", str(WAREHOUSE), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 4
    assert {item["rule_id"] for item in payload} == {"LOB-FIN-01", "PRJ-TZ-02"}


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


def test_run_demo_script_is_valid_bash():
    script = ROOT / "demo" / "run_demo.sh"
    text = script.read_text(encoding="utf-8")
    assert "--skip-agents" in text
    assert "--bench" in text
    assert "--fresh" in text
    assert "carryover-demo-" in text
    assert "--approve-mcps" in text
    assert "CURSOR_AGENT" in text
    assert "git init -q" in text
    assert "git add -A" in text
    assert 'commit -q -m "workspace start"' in text
    assert "user.name=carryover" in text
    assert "user.email=carryover@example.invalid" in text
    assert ".cursor/" in text
    for label in ("Session 1", "Session 2"):
        section = text.split(label, 1)[1].split("banner ", 1)[0]
        assert section.index("commit_workspace_start") < section.index("carryover connect")
    proc = subprocess.run(["bash", "-n", str(script)], check=False, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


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
    assert "evening orders show up on the next day" in session1
    assert "New York local time with no offset" in session1
    lowered = session1.lower()
    assert "cents" not in lowered
    assert "numeric" not in lowered
    assert "refund" not in lowered
    assert "america/new_york" not in lowered
    assert "stg_shop__refunds.sql" in session2
    for word in ("cents", "pii", "utc", "sha256", "numeric"):
        assert word not in session2.lower()


def test_timezone_fact_is_not_in_seeded_docs():
    scoring = (ROOT / "demo" / "scoring" / "learned_rules.json").read_text(encoding="utf-8")
    assert "PRJ-TZ-02" in scoring
    assert "America/New_York" in scoring
    assert scoring.startswith("{")
    assert "Ground truth used only by the checker to score results. It is never given to agents and is not seeded into Meko." in scoring
    banned = ("america/new_york", "new york")
    corpus = list((ROOT / "demo" / "knowledge").glob("*.md"))
    corpus.append(ROOT / "demo" / "standards.json")
    corpus.extend((ROOT / "demo" / "warehouse").rglob("*"))
    for path in corpus:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8").lower()
        for phrase in banned:
            assert phrase not in text, path
    adr = (ROOT / "demo" / "knowledge" / "adr-0008-timezone-policy.md").read_text(encoding="utf-8")
    lineage = (ROOT / "demo" / "knowledge" / "lineage.md").read_text(encoding="utf-8")
    assert "Sources are assumed UTC unless documented." in adr
    assert "Sources are assumed UTC unless documented." in lineage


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
