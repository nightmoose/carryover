import json

from carryover.evalset import after_credit, baseline_credit, build_cases, run_eval


def test_case_count_between_30_and_50_and_ids_unique():
    cases = build_cases()
    assert 30 <= len(cases) <= 50
    ids = [case.id for case in cases]
    assert len(ids) == len(set(ids))


def test_labels_are_valid_and_both_present():
    cases = build_cases()
    labels = {case.label for case in cases}
    assert labels == {"verified", "unverified"}
    assert sum(1 for case in cases if case.label == "verified") >= 10
    assert sum(1 for case in cases if case.label == "unverified") >= 10


def test_build_cases_is_deterministic():
    first = [case.to_dict() for case in build_cases()]
    second = [case.to_dict() for case in build_cases()]
    assert first == second


def test_verified_cases_mostly_credited_by_trace_and_unverified_mostly_refused():
    cases = build_cases()
    verified = [case for case in cases if case.label == "verified"]
    unverified = [case for case in cases if case.label == "unverified"]
    assert all(after_credit(case)[0] for case in verified)
    refused = [case for case in unverified if not after_credit(case)[0]]
    assert len(refused) == len(unverified)  # trace.py now requires a different agent; no disagreements


def test_baseline_overcredits_relative_to_trace():
    cases = build_cases()
    before_credits = sum(1 for case in cases if baseline_credit(case))
    after_credits = sum(1 for case in cases if after_credit(case)[0])
    before_false = sum(1 for case in cases if baseline_credit(case) and case.label == "unverified")
    after_false = sum(1 for case in cases if after_credit(case)[0] and case.label == "unverified")
    assert before_false > after_false
    assert before_credits > after_credits


def test_run_eval_writes_report_files_and_is_deterministic(tmp_path):
    out = tmp_path / "eval"
    first = run_eval(out)
    raw_json = (out / "provenance-eval.json").read_text(encoding="utf-8")
    raw_md = (out / "provenance-eval.md").read_text(encoding="utf-8")
    cases_raw = (out / "provenance-cases.json").read_text(encoding="utf-8")
    cases = json.loads(cases_raw)
    assert 30 <= len(cases) <= 50
    assert first["case_count"] == len(cases)

    out2 = tmp_path / "eval2"
    second = run_eval(out2)
    assert (out2 / "provenance-eval.json").read_text(encoding="utf-8") == raw_json
    assert (out2 / "provenance-eval.md").read_text(encoding="utf-8") == raw_md
    assert (out2 / "provenance-cases.json").read_text(encoding="utf-8") == cases_raw
    assert first["arms"] == second["arms"]


def test_eval_report_has_no_findings_now_that_self_reuse_is_fixed():
    summary = run_eval("/tmp/carryover-test-eval-findings")
    assert summary["findings"] == []
    after_arm = next(arm for arm in summary["arms"] if arm["arm"].startswith("after"))
    assert after_arm["recall"] == 1.0
    assert after_arm["false_credits"] == 0
    assert after_arm["precision"] == 1.0
    self_reuse = next(row for row in summary["per_category"] if row["category"] == "unverified_same_agent_self_reuse")
    assert self_reuse["after_credited"] == 0


def test_cli_eval_subcommand(tmp_path, capsys):
    from carryover.cli import main

    out = tmp_path / "eval-cli"
    assert main(["eval", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "Provenance eval" in printed
    assert (out / "provenance-eval.md").is_file()
    assert (out / "provenance-eval.json").is_file()
    assert (out / "provenance-cases.json").is_file()
