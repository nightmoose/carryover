# Carryover -- ContextCon submission (draft v2)

> **DRAFT.** This is a working draft of an updated submission writeup for review before anything is submitted. Nothing in this file has been sent anywhere. Theme: "One Memory, Every Coding Agent"; also targets "Best auditability: Show Your Work."

## One line

Carryover is a shared team memory for data-pipeline coding agents, built on Meko. Its decision trace prints a cross-agent "learned by ..., applied by ..." line only when Meko's own call log proves it -- otherwise it says so.

## The guarantee

Carryover's decision trace (`carryover/trace.py`) prints:

```
learned by <agent A> in <session A>, applied by <agent B> in <session B>
```

only when:

1. Meko's call log (`GET /api/v1/calls` on local Meko) shows agent B searching **this datapack** and getting hits in the memory or knowledge-base bucket, and
2. agent B's decision (its reasoning, or its `retrieved`/`cited` metadata) names the lesson's memory id or its rule id.

If either condition fails, the line is `not verified: <reason>` instead -- naming exactly what's missing (no search on this datapack, no citation, or the call log being unavailable). Nothing is credited on an agent's word alone. A separate, deterministic, offline checker (`carryover/check.py`) backs every "fixed" claim with a rule id, independent of what any agent self-reports.

## The stakes

Priya is the analytics lead at Northwind Outfitters, a fictional retailer used throughout this repo's demo. Two real problems live in `demo/warehouse`:

1. **Money.** `stg_shop__orders.sql` casts `amount_cents` to float and calls it `revenue`. Integer cents, read as dollars -- the dashboard is about 100x too high.
2. **Time.** The shop platform stores `created_at` in `America/New_York` local time with no UTC offset. Evening orders land on the next calendar day. This fact is written down nowhere in this repo's docs, ADRs, or standards -- a human has to tell one coding agent, once, and that agent has to carry the lesson forward on its own, for every other agent on the team, in every later session.

Carryover is the piece of infrastructure that makes that handoff real and provable, instead of a one-off Slack message that disappears when the session ends.

## Step by step: command to Meko feature

| Step | Carryover command / protocol step | Meko feature |
| --- | --- | --- |
| Seed standards and team docs | `python -m carryover init` | `knowledgebase_upload_file`, `memory_add`, `memory_promote` |
| A coding agent connects | `python -m carryover connect` | writes the MCP config (`.cursor/mcp.json` / `.mcp.json`) |
| Agent searches before editing | agent protocol step 1 | `context_search` |
| Agent logs its decision | agent protocol step 3 | `conversation_add_message` (input, output, reasoning, plan) |
| Agent promotes a new lesson | agent protocol step 4 | `memory_add` then `memory_promote` |
| Checker verifies the warehouse | `python -m carryover check` | none -- local, deterministic, no Meko call |
| Trace explains what happened | `python -m carryover trace` / `explain` | `conversation_list`/`conversation_get`, `memory_get_all`, the local call log, `artifact_put` |

## Judge Mode

```bash
python -m carryover judge
```

One command. No login, no Meko server, no coding agent, no network, finishes in seconds. Six scripted scenarios:

1. The stakes above.
2. The deterministic checker, run live on the seeded bugs in `demo/warehouse`.
3. A **replay** of the recorded verified run in `docs/example-run-2/trace.md` -- a real two-agent session, already committed to this repo -- showing the honest cross-agent line and the call-log evidence behind it.
4. Three cases, drawn from the eval suite below, where Carryover correctly refuses to credit a handoff, with the exact `not verified: <reason>` line it prints for each.
5. The measured before/after numbers from the evaluation suite (next section).
6. One full decision, explained end to end -- the "can a judge who has never seen this system explain one decision from its trace in under two minutes?" check, applied to itself.

`--scenario N` runs a single scenario; `--interactive` pauses between scenarios when stdin is a terminal; `--out DIR` writes a markdown transcript (default `out/judge.md`).

## Evaluation: does the guarantee actually hold?

`carryover/evalset.py` builds 40 synthetic, labeled cases exercising `carryover.trace.render_trace` directly -- no live Meko server, no coding agent. Each case is a "session A learns a lesson, session B applies it" pair of conversations with a hand-labeled ground truth: `verified` (a real cross-agent handoff happened and is evidenced) or `unverified` (it should not be credited -- missing search, wrong datapack, no citation, unavailable call log, a citation that resolves to the wrong lesson, a claim made only in output text, or same-agent self-reuse).

Two arms score every case:

- **before** -- a "trust the agent's claim" baseline, defined only in `carryover/evalset.py` for contrast and never shipped as a feature: credit the handoff whenever B's decision text or metadata mentions the lesson's memory id, its rule id, or the phrase "team lesson," ignoring the call log entirely.
- **after** -- the real `carryover.trace.render_trace`: credit the handoff only when the rendered report prints a "learned by ..., applied by ..." line, not a "not verified: ..." line.

Measured by running `python -m carryover eval` on 2026-12-21 (reproduce with the same command; the run is deterministic):

| arm | credited | false credits | missed true handoffs | precision | recall |
| --- | --- | --- | --- | --- | --- |
| before (trust the agent's claim) | 37 | 24 | 3 | 35.1% | 81.2% |
| after (carryover trace) | 16 | 0 | 0 | 100.0% | 100.0% |

Full breakdown by category (13 categories, 3-4 cases each): `docs/eval/provenance-eval.md`. Labeled cases themselves, for inspection: `docs/eval/provenance-cases.json`.

**Caveats, stated plainly:**

- All 40 cases are synthetic, hand-built in Python. None involve a live coding agent, a Meko server, or real conversation data.
- The "before" baseline is a simple heuristic defined in this repo for contrast, not a real product or a claim about what any shipped agent does.
- This measures whether `carryover.trace`'s provenance line matches a hand-labeled ground truth over 40 constructed scenarios -- not a statistically powered study, and not a measurement of how often real coding agents make these mistakes in the wild.
- **A real finding, fixed rather than hidden:** building the eval suite found that `carryover.trace` credited a "learned by X, applied by X" line when the *same* agent reused its own lesson across two sessions, even though the guarantee is specifically framed around a *different* agent applying it -- the code checked that the session differed, not that the agent did. 3 of 40 cases, all in `unverified_same_agent_self_reuse`, exposed it. This branch fixes it in `carryover/trace.py`'s `_provenance_line`: same agent, later session now prints `not verified: learned and applied by the same agent (<agent>) in a later session`, never a credited line. The 100.0%/100.0% precision/recall above is the measured result after that fix, with zero findings in `docs/eval/provenance-eval.md`.

## Existing agent bench (end-to-end, real agents)

Separately from the synthetic provenance eval, `python -m carryover bench` runs real coding agents end to end on session 2 (add a refunds staging model), on a ~32k-token synthetic knowledge corpus, n=3 per arm, one task, agent Cursor CLI composer-2.5:

| arm | violations (run 1, 2, 3) | mean input tokens | mean output tokens | mean seconds |
| --- | --- | --- | --- | --- |
| none | 2, 3, 2 | 30,747 | 1,846 | 24.4 |
| stuffed | 1, 1, 1 | 48,100 | 1,527 | 51.3 |
| meko | 0, 0, 0 | 59,322 | 5,265 | 48.9 |

The Meko arm produced 0 violations in all 3 runs; the lesson it applied (the New York time-zone conversion) exists only in Meko's shared memory, never in the stuffed-docs baseline. Meko did not reduce input tokens in this small setup -- MCP tool schemas and multiple searches are billed too, and the token savings Meko advertises show up as the corpus grows, which this small demo does not exercise. Full numbers: `docs/bench/run1.json`, `run2.json`, `run3.json`, and the README's Results section.

The real two-agent proof behind this table is `docs/example-run-2/trace.md` (and the earlier `docs/example-run/README.md`): agent A learned the timezone lesson in one session; agent B, in a separate session from a fresh copy of the repo, applied it with 0 violations introduced.

## Auditability: the two-minute check

Read `out/trace.md` (or run `python -m carryover judge --scenario 6`) from the top:

1. **Decision story** -- at most ten lines, readable by a non-engineer: who learned what, who applied it, what the checker found.
2. **Decisions** -- one card per decision: what the agent did, why, the evidence (resolved to its original author and session), the plan, the files, the rule ids, and -- when earned -- the cross-agent provenance line.
3. **Audit report** -- counts of sessions, decisions, call-log searches, memories added/promoted, rule ids covered, and violations before/after.

The same report is saved into the datapack as an artifact (`artifact_put`), and its content hash is printed so the artifact can be verified against what was shown.

## What's not claimed

- This is not a general-purpose provenance system; it is scoped to one demo warehouse, one checker, and one narrow cross-agent story.
- The checker is regex/text over `models/**/*.sql` and `schema.yml`, not a SQL parser.
- The eval suite's "before" baseline is illustrative, not an indictment of any real competing tool.
- The same-agent self-reuse gap above was real; it is fixed in this branch (`carryover/trace.py`), and the eval numbers above reflect the fix.

## Links

- Demo video: https://youtu.be/RECWBwsw-d8
- Recorded trace (no install required): `docs/example-run-2/trace.md`
- Repository: this repo, MIT licensed (`LICENSE`)
