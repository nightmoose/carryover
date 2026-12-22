from carryover.cli import main
from carryover.judge import run_judge


def test_run_judge_end_to_end_writes_transcript(tmp_path):
    out = tmp_path / "judge.md"
    transcript = run_judge(out=out)
    assert out.is_file()
    assert out.read_text(encoding="utf-8") == transcript
    for marker in [
        "Scenario 1 of 6",
        "Scenario 2 of 6",
        "Scenario 3 of 6",
        "Scenario 4 of 6",
        "Scenario 5 of 6",
        "Scenario 6 of 6",
        "Priya",
        "Northwind Outfitters",
    ]:
        assert marker in transcript


def test_run_judge_is_deterministic(tmp_path):
    first = run_judge(out=tmp_path / "a" / "judge.md")
    second = run_judge(out=tmp_path / "b" / "judge.md")
    assert first == second


def test_scenario_2_shows_deterministic_checker_violations(tmp_path):
    transcript = run_judge(scenario=2, out=tmp_path / "judge.md")
    assert "PRJ-TZ-02" in transcript
    assert "LOB-FIN-01" in transcript
    assert "violation(s)" in transcript


def test_scenario_3_replays_recorded_run(tmp_path):
    transcript = run_judge(scenario=3, out=tmp_path / "judge.md")
    assert "learned by cursor-grok" in transcript
    assert "applied by cursor-composer" in transcript
    assert "REPLAY of the recorded verified run" in transcript


def test_scenario_4_prints_not_verified_lines(tmp_path):
    transcript = run_judge(scenario=4, out=tmp_path / "judge.md")
    assert transcript.count("not verified:") >= 3
    assert "no search on this datapack returned memories or knowledge-base hits" in transcript
    assert "decision does not cite the learning memory id or its rule id" in transcript
    assert "call log unavailable" in transcript


def test_scenario_5_prints_measured_table_and_writes_eval_files(tmp_path):
    out = tmp_path / "judge.md"
    transcript = run_judge(scenario=5, out=out)
    assert "precision" in transcript
    assert "recall" in transcript
    assert (out.parent / "judge-eval" / "provenance-eval.md").is_file()


def test_scenario_6_explains_one_decision(tmp_path):
    transcript = run_judge(scenario=6, out=tmp_path / "judge.md")
    assert "### Decision" in transcript
    assert "stg_shop__refunds" in transcript
    assert "two minutes" in transcript


def test_invalid_scenario_rejected(tmp_path):
    import pytest

    with pytest.raises(ValueError):
        run_judge(scenario=99, out=tmp_path / "judge.md")


def test_cli_judge_subcommand_default_and_single_scenario(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["judge", "--out", "out/judge.md"]) == 0
    printed = capsys.readouterr().out
    assert "Scenario 1 of 6" in printed
    assert "Scenario 6 of 6" in printed
    assert (tmp_path / "out" / "judge.md").is_file()

    assert main(["judge", "--scenario", "1", "--out", "out/judge-one.md"]) == 0
    printed_one = capsys.readouterr().out
    assert "Scenario 1 of 6" in printed_one
    assert "Scenario 2 of 6" not in printed_one
