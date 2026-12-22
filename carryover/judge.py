"""Judge Mode (`python -m carryover judge`): a no-login, no-network walkthrough.

Six scripted scenarios, in order. Nothing here calls a live Meko server or a
coding agent:

  1. the stakes (persona, the two seeded bugs) -- plain text.
  2. the deterministic checker -- runs carryover/check.py on demo/warehouse.
  3. learn once, apply everywhere -- REPLAYS the recorded verified run in
     docs/example-run-2/trace.md (a real two-agent run, already committed).
  4. honest provenance -- renders three synthetic eval cases from
     carryover/evalset.py and prints the exact "not verified: ..." line.
  5. the measured result -- runs the eval suite and prints its before/after
     numbers.
  6. explain one decision -- replays one full decision card from
     docs/example-run-2/trace.md.

Output is deterministic apart from the wall-clock each run takes.
"""

from __future__ import annotations

import sys
from pathlib import Path

from carryover.check import check
from carryover.evalset import after_credit, build_cases, run_eval
from carryover.seed import default_demo

_ROOT = Path(__file__).resolve().parents[1]
_EXAMPLE_RUN = _ROOT / "docs" / "example-run-2" / "trace.md"
_SCENARIO_NUMBERS = (1, 2, 3, 4, 5, 6)
_HONEST_PROVENANCE_CATEGORIES = (
    "unverified_wrong_datapack",
    "unverified_no_citation",
    "unverified_call_log_unavailable",
)


def _rule(title: str) -> str:
    bar = "-" * max(8, len(title) + 4)
    return f"{bar}\n  {title}\n{bar}"


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _read_example_run() -> str:
    if not _EXAMPLE_RUN.is_file():
        raise FileNotFoundError(f"recorded run not found: {_EXAMPLE_RUN}")
    return _EXAMPLE_RUN.read_text(encoding="utf-8")


def _slice(text: str, start: str, end: str) -> str:
    start_at = text.index(start)
    end_at = text.index(end, start_at + len(start))
    return text[start_at:end_at].strip()


def scenario_1_stakes() -> str:
    lines = [
        _rule("Scenario 1 of 6 -- The stakes"),
        "",
        "Priya is the analytics lead at Northwind Outfitters, a fictional retailer",
        "used throughout this repo's demo. Two real bugs sit in demo/warehouse",
        "right now:",
        "",
        "  1. Money: stg_shop__orders.sql casts amount_cents to float and calls",
        "     it `revenue`. Integer cents read as dollars -- the dashboard reads",
        "     about 100x too high.",
        "  2. Time: the shop platform stores created_at in America/New_York",
        "     local time with no UTC offset. Evening orders land on the next",
        "     calendar day. That fact is written down nowhere in this repo's",
        "     docs, ADRs, or standards -- a human has to tell an agent once,",
        "     and the agent has to carry it forward itself.",
        "",
        "The next five scenarios: a deterministic checker that catches bug 1",
        "today (scenario 2); a real, recorded run where one agent learned bug",
        "2's fix and a second agent, in a separate session, applied it",
        "(scenario 3); what Carryover refuses to credit when that evidence is",
        "missing (scenario 4); measured numbers for how often a naive",
        "'trust the agent' baseline gets that wrong (scenario 5); and one",
        "decision explained end to end (scenario 6).",
    ]
    return "\n".join(lines)


def scenario_2_checker() -> str:
    demo = default_demo()
    warehouse = demo / "warehouse"
    violations = check(warehouse)
    try:
        label = warehouse.relative_to(_ROOT)
    except ValueError:
        label = warehouse
    lines = [
        _rule("Scenario 2 of 6 -- The deterministic checker"),
        "",
        f"`python -m carryover check {label}` -- local, offline, no Meko, no agent:",
        "",
    ]
    for item in violations:
        lines.append(f"  {item.file}:{item.line}: {item.rule_id}: {item.message}")
    lines.append("")
    lines.append(f"{len(violations)} violation(s). Same input, same output, every time this runs.")
    return "\n".join(lines)


def scenario_3_replay() -> str:
    text = _read_example_run()
    story = _slice(text, "# Decision story", "# Decisions")
    handoff = next(line.strip("- ").strip() for line in story.splitlines() if "learned by" in line)
    searches = _slice(text, "## cursor-composer", "### Decision")
    search_lines = [line for line in searches.splitlines() if line.startswith("- ")][:4]
    lines = [
        _rule("Scenario 3 of 6 -- Learn once, apply everywhere"),
        "",
        "REPLAY of the recorded verified run (docs/example-run-2/trace.md) --",
        "two real Cursor CLI agents, one local Meko datapack:",
        "",
        f"  {handoff}",
        "",
        "The call-log evidence behind that line -- cursor-composer's own",
        "searches before it wrote the refunds model:",
        "",
    ]
    lines.extend(f"  {line}" for line in search_lines)
    lines.append("")
    lines.append("Full trace: docs/example-run-2/trace.md")
    return "\n".join(lines)


def scenario_4_honest_provenance() -> str:
    by_category: dict[str, object] = {}
    for case in build_cases():
        if case.category in _HONEST_PROVENANCE_CATEGORIES and case.category not in by_category:
            by_category[case.category] = case
    lines = [
        _rule("Scenario 4 of 6 -- Honest provenance"),
        "",
        "Three synthetic cases (carryover/evalset.py) where a cross-agent",
        "handoff is claimed but should NOT be credited, and the exact line",
        "carryover.trace prints for each -- OFFLINE, synthetic data, no Meko:",
        "",
    ]
    for category in _HONEST_PROVENANCE_CATEGORIES:
        case = by_category[category]
        _credited, trace_lines = after_credit(case)
        reason = next((line for line in trace_lines if line.startswith("not verified")), None)
        reason = reason or "(no provenance claim was attempted for this case)"
        lines.append(f"  [{case.id}] {case.scenario}")
        lines.append(f"    -> {reason}")
        lines.append("")
    return "\n".join(lines).rstrip()


def scenario_5_measured_result(eval_dir: str | Path) -> str:
    summary = run_eval(eval_dir)
    lines = [
        _rule("Scenario 5 of 6 -- The measured result"),
        "",
        f"`python -m carryover eval` over {summary['case_count']} synthetic, labeled",
        "cases (before = trust the agent's claim; after = carryover.trace's",
        "honest line):",
        "",
        "  arm                                 credited  false credits  missed  precision  recall",
    ]
    for arm in summary["arms"]:
        lines.append(
            "  {arm:<35s} {credited:>8d}  {false_credits:>13d}  {missed:>6d}  {precision:>9s}  {recall:>6s}".format(
                arm=arm["arm"][:35],
                credited=arm["credited"],
                false_credits=arm["false_credits"],
                missed=arm["missed_true_handoffs"],
                precision=_pct(arm["precision"]),
                recall=_pct(arm["recall"]),
            )
        )
    lines.append("")
    lines.append("Full report: docs/eval/provenance-eval.md. Caveat: synthetic cases, not live agents.")
    lines.append("")
    lines.append(
        "This eval suite found a real gap: same-agent reuse across sessions (the same"
    )
    lines.append(
        "agent reusing its own lesson in a later session) was credited as a cross-agent"
    )
    lines.append(
        "handoff, because trace.py only checked that the session differed, not the agent."
    )
    lines.append(
        "That is fixed in this branch (carryover/trace.py's _provenance_line); the numbers"
    )
    if summary["findings"]:
        lines.append(
            f"above are measured after the fix, and {len(summary['findings'])} case(s) still "
            "disagree with the hand-labeled ground truth -- see docs/eval/provenance-eval.md's "
            "Findings section."
        )
    else:
        lines.append(
            "above are measured after the fix, with zero findings: every case now matches its "
            "hand-labeled ground truth."
        )
    return "\n".join(lines)


def scenario_6_explain() -> str:
    text = _read_example_run()
    session_start = text.index("## cursor-composer")
    decision_start = text.index("### Decision", session_start)
    decision_end = text.index("# Audit report", decision_start)
    card = text[decision_start:decision_end].strip()
    lines = [
        _rule("Scenario 6 of 6 -- Explain one decision"),
        "",
        "The auditability bar: can a judge who has never seen this system",
        "explain one decision from its trace in under two minutes? One full",
        "decision card, replayed from docs/example-run-2/trace.md:",
        "",
    ]
    lines.extend(f"  {line}" for line in card.splitlines())
    return "\n".join(lines)


def _scenario_text(number: int, eval_dir: str | Path) -> str:
    builders = {
        1: scenario_1_stakes,
        2: scenario_2_checker,
        3: scenario_3_replay,
        4: scenario_4_honest_provenance,
        6: scenario_6_explain,
    }
    if number == 5:
        return scenario_5_measured_result(eval_dir)
    builder = builders.get(number)
    if builder is None:
        raise ValueError(f"unknown scenario {number}; expected one of {_SCENARIO_NUMBERS}")
    return builder()


def _transcript(sections: list[str]) -> str:
    lines = ["# Carryover judge mode transcript", ""]
    for section in sections:
        lines.append("```")
        lines.append(section)
        lines.append("```")
        lines.append("")
    return "\n".join(lines)


def run_judge(
    *,
    scenario: int | None = None,
    interactive: bool = False,
    out: str | Path = "out/judge.md",
) -> str:
    if scenario is not None and scenario not in _SCENARIO_NUMBERS:
        raise ValueError(f"unknown scenario {scenario}; expected one of {_SCENARIO_NUMBERS}")
    out_path = Path(out)
    eval_dir = out_path.parent / "judge-eval"
    numbers = [scenario] if scenario is not None else list(_SCENARIO_NUMBERS)
    sections: list[str] = []
    for index, number in enumerate(numbers):
        text = _scenario_text(number, eval_dir)
        print(text)
        print()
        sections.append(text)
        if interactive and index < len(numbers) - 1 and sys.stdin.isatty():
            input("-- press enter to continue --")
    transcript = _transcript(sections)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(transcript, encoding="utf-8")
    print(f"transcript written to {out_path}")
    return transcript
