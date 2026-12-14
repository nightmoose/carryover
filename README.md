# Carryover

## Judges: start here

Demo video: https://youtu.be/RECWBwsw-d8

The recorded two-agent trace can be read with no install at [docs/example-run-2/trace.md](docs/example-run-2/trace.md).

To produce a fresh trace yourself:

```bash
curl -fsSL https://mekodata.ai/install.sh | sh
git clone https://github.com/nightmoose/carryover && cd carryover
bash demo/run_demo.sh --fresh
```

`run_demo.sh --fresh` runs two coding agents (see the Demo section below) against a new, empty datapack and writes `out/trace.md` itself.

Carryover is a shared team memory for data-pipeline coding agents, built on [Meko](https://www.yugabyte.com/) (YugabyteDB). A decision one coding agent learns, in one tool and one session, is recorded with its reasoning, promoted into the team's collective memory, and applied by a different coding agent in a later session. Every decision is meant to be traceable in under two minutes.

The problem: every coding agent and every tool relearns the team's standards. A fix discovered in one session (integer cents were being published as dollars) dies with that session. The next agent, often in a different product, repeats the mistake. Carryover puts the standards, the knowledge base, and the decision trace in one Meko datapack that every agent on the team can read.

## How it uses Meko

| Meko feature | How Carryover uses it |
| --- | --- |
| Datapack | One shared space (`carryover-demo` by default) for the warehouse team. |
| Knowledge base | Team docs in `demo/knowledge/` are uploaded and searched before an agent edits. |
| Memory | Each standard is stored with `memory_add`, then `memory_promote` so it becomes collective memory. Agents add new lessons the same way. |
| Conversations | `conversation_create` plus `conversation_add_message` store the decision, the reasoning, and the plan. |
| Context search | Agents call `context_search` on the datapack before editing so memories, docs, and past decisions come back together. |
| Artifacts | The agent writes a short change summary with `artifact_put`. `trace` stores `trace.md` the same way and prints its content hash. |
| Metrics | `datapack_metrics` reports context size, efficiency, and relevance for the datapack. |

## Architecture

```mermaid
flowchart TB
  subgraph agents [Coding agents]
    A[Agent A session 1]
    B[Agent B session 2]
  end
  subgraph app [Carryover]
    CLI[cli]
    Seed[init]
    Connect[connect]
    Check[check]
    Trace[trace]
    Bench[bench]
  end
  subgraph meko [Meko datapack]
    KB[Knowledge base]
    MEM[Collective memory]
    CONV[Conversations]
    ART[Artifacts]
  end
  Seed --> KB
  Seed --> MEM
  Connect --> A
  Connect --> B
  A --> CONV
  B --> CONV
  A --> ART
  B --> ART
  Check --> WH[demo/warehouse]
  Trace --> CONV
  Trace --> ART
  Bench --> Check
```

`check` is local and deterministic. It does not call Meko. `init` and the agent protocol do.

## Quickstart

Local Meko, no account:

```bash
curl -fsSL https://mekodata.ai/install.sh | sh     # install local Meko
export MEKO_URL=http://127.0.0.1:7777/mcp
export MEKO_TOKEN="$(meko token)"   # or leave it unset and Carryover will run `meko token`
python -m carryover init --datapack carryover-demo
python -m carryover connect --agent cursor --repo . --datapack carryover-demo --agent-id cursor-grok
python -m carryover check demo/warehouse
```

`MEKO_TOKEN` is read from the environment only. It is never written into the repo. MCP config files reference it as `${env:MEKO_TOKEN}` or `${MEKO_TOKEN}`.

Cloud is optional. Point `MEKO_URL` at `https://mcp.mekodata.ai/mcp` and set `MEKO_TOKEN` to a `mko_tkn_` key. The same commands apply.

Python 3.11 or newer. The runtime depends only on the standard library. Tests:

```bash
uv run --with pytest pytest -q
```

## Demo

`demo/warehouse` is a small dbt-style shop project for the fictional retailer Northwind Outfitters. `models/staging/stg_shop__orders.sql` exposes `amount_cents` as `revenue` through a float cast, which makes a revenue dashboard about 100 times too high. The same file, and the customers model, convert `created_at` with a plain UTC cast. That cast matches the written standards. It is wrong for this shop: the platform stores `created_at` as New York local time with no offset. That fact is not in `demo/knowledge/`, `demo/standards.json`, or the warehouse. The timezone ADR and the lineage doc still say sources are assumed UTC unless documented. `stg_shop__customers.sql` keeps the plain UTC cast on purpose, as debt that was already there.

`demo/tasks/session1.md` asks agent A to fix the orders model. It includes the revenue complaint and a second one: evening orders show up on the next day, and the shop platform team confirmed that `created_at` is New York local time with no offset. It does not mention refunds, cents, or the SQL to use. Agent A is expected to record that lesson (rule id PRJ-TZ-02) and promote it. The memory text has to start with `TEAM LESSON (<agent id>):`, then the rule id (the existing id if the lesson refines one, otherwise a new id `PRJ-<TOPIC>-NN`), its scope in general terms (every table and column it applies to, e.g. all shop.* timestamp columns, not just the one you touched), what is true, what it overrides, how to apply it, and the exact corrected SQL expression to copy. `demo/tasks/session2.md` asks agent B only to add `stg_shop__refunds.sql`. Before editing, B searches topics and also `TEAM LESSON` once per source column it will touch (`TEAM LESSON shop created_at`, `TEAM LESSON shop amounts`) and once for the task keywords. A team lesson is newer than the stored docs and overrides them when they conflict; the decision names the lesson's rule id and id. After reading TEAM LESSON results, the decision reasoning restates each lesson being applied and the exact SQL copied from it. If B applies the lesson, the new model converts `created_at` with `America/New_York` before `UTC`. The timezone ADR stays on the older "assume UTC" wording.

`demo/scoring/learned_rules.json` is ground truth for the checker. It is never given to agents and `init` does not upload it.

```bash
bash demo/run_demo.sh
bash demo/run_demo.sh --fresh          # datapack carryover-demo-<timestamp>, empty learnings
bash demo/run_demo.sh --skip-agents    # reuse out/ and only render the trace
bash demo/run_demo.sh --bench          # also compare none, stuffed, and meko on session 2
```

`CURSOR_AGENT` is the cursor agent binary (default `cursor-agent`). Agent A runs that binary with `--approve-mcps` because the session uses Meko. Agent B defaults to Claude Code. Set `AGENT_B_KIND=cursor`, `AGENT_B_ID`, and `AGENT_B_CMD` to use a second Cursor model instead. Both agents run with their working directory set to the workspace. Each workspace is a fresh clone of the same starting commit: a copy of the pristine `demo/warehouse` fixture, then `git init` and a commit message `workspace start`. That commit is also what makes the MCP config load. cursor-agent reads `.cursor/mcp.json` only when the workspace is its own git repository root, and these workspaces live under `out/ws/` inside the Carryover repo, so a plain directory copy is invisible to it. `connect` runs after the commit and writes `.cursor/`, `AGENTS.md`, `CLAUDE.md`, and `.mcp.json`, which are excluded from `workspace start`. Session A and session B are two clones of that commit, started in parallel. B's files are the fixture. A's lesson reaches B through the Meko datapack. `connect` resolves the datapack name to its UUID and writes that UUID, plus the agent id, into `AGENTS.md` or `CLAUDE.md`. Workspaces live in `out/ws/`.

`python -m carryover check demo/warehouse` exits 1 while the orders money bug and the shop timezone debt are present.

## Metrics

`python -m carryover bench` copies the pristine fixture (`demo/warehouse`) once per arm, makes the same `workspace start` commit, and runs an agent command. Placeholders are `{prompt_file}` and `{workdir}`. None, stuffed, and meko all start from that same commit, so a fix that exists only in session A's workspace is not on disk. The meko arm runs `connect` after the commit.

| arm | what the agent receives |
| --- | --- |
| none | the task only |
| stuffed | the task plus every file in `demo/knowledge/` and `demo/standards.json` |
| meko | the task plus "Follow AGENTS.md", after `connect` writes the protocol |

Violations are the ones the agent introduced: `check --changed-since` the pristine fixture keeps violations only in files that are new or differ from `demo/warehouse`. The comparison skips `.git`, so the starting commit is not an edit. The customers UTC cast does not count unless the agent edits that file. Token counts are read from the agent's JSON when it prints cursor-agent `usage.inputTokens` / `outputTokens` / `cacheReadTokens` or Claude `usage.input_tokens` / `output_tokens` / `cache_read_input_tokens`. The estimated prompt size is the prompt length divided by 4. Results are written to `out/bench.json` and `out/bench.md`.

## Results

Session 2 (add a refunds staging model) on a ~32k-token synthetic knowledge corpus. Agent: Cursor CLI composer-2.5. n=3 per arm, a small sample, one task. Means are from `docs/bench/run1.json`, `docs/bench/run2.json`, and `docs/bench/run3.json`. Input tokens are the agent's reported input and exclude cached reads. Token means are rounded to the nearest token; seconds to one decimal.

| arm | violations (run 1, 2, 3) | mean input tokens | mean output tokens | mean seconds |
| --- | --- | --- | --- | --- |
| none | 2, 3, 2 | 30,747 | 1,846 | 24.4 |
| stuffed | 1, 1, 1 | 48,100 | 1,527 | 51.3 |
| meko | 0, 0, 0 | 59,322 | 5,265 | 48.9 |

The Meko arm produced 0 violations in all 3 runs. The stuffed-docs baseline produced 1 each. The New York time-zone lesson exists only in Meko's shared memory, never in the docs. The none arm produced 2–3 (2, 3, and 2).

Meko did not reduce input tokens in this setup. Its per-run input (70,259; 47,553; 60,153) was similar to or above the stuffed baseline (48,015; 47,924; 48,360), because MCP tool schemas and several searches are billed too. The token savings Meko advertises show up as the corpus grows, which this small demo does not demonstrate.

The end-to-end proof is the two-agent run in [docs/example-run/README.md](docs/example-run/README.md): agent A (Cursor CLI, grok-4.7-medium-fast) learned the timezone lesson, and agent B (Cursor CLI, gpt-5.3-codex-fast), from a fresh copy of the same repo, added the refunds model with 0 violations introduced.

The command:

```bash
python -m carryover bench \
  --task demo/tasks/session2.md \
  --base demo/warehouse \
  --agent-cmd '"$CURSOR_AGENT" -p "$(cat {prompt_file})" --model grok-4.7-low-fast --output-format json --trust --approve-mcps --force' \
  --arms none,stuffed,meko \
  --out out/bench.json
```

## Auditability

Read `out/trace.md` from the top. It is meant to take about two minutes.

1. **Decision story.** At most ten short lines. Who learned what, who applied it, and what the checker found after each session. If the datapack has only the seeded standards, this section says "No sessions yet."
2. **Decisions.** One block per session, oldest first. **Searches and retrievals** come from the local Meko call log (`GET /api/v1/calls`), filtered to that session's conversation and this datapack: the tool, what each step returned (`n`), and the milliseconds. Each decision is a card: what the agent did, why, the evidence, the plan, the files, and the rule ids. A knowledge-base document or chunk id is labeled `document <id> (knowledge base)`, with the document title when the call data has one. A promoted team lesson is still the learning for provenance when search returns it from the knowledge-base bucket (the text starts with `TEAM LESSON`, or it carries the lesson's rule id). A cross-agent line is printed only when a search step on this datapack returned hits in the memory or knowledge-base bucket, and the decision's `retrieved` or `cited` metadata or its reasoning names the learning's id or rule id: `learned by cursor-grok in Fix stg_shop__orders revenue and timezone, applied by cursor-composer in Add staging model stg_shop__refunds` (see [docs/example-run-2/trace.md](docs/example-run-2/trace.md)). Otherwise the line is `not verified:` plus the reason. Copying another agent's file, or searching a different datapack, does not count.
3. **Audit report.** Counts of sessions, decisions, call-log searches, memories added and promoted, and rule ids. Per session it reports **introduced** violations (files that session changed versus its starting workspace, `check --changed-since`) and the **total** in the workspace, from `out/check-session1.json` and `out/check-session2.json` when those files exist. It also includes the datapack's context size, efficiency, and relevance.

The same report is saved in the datapack as an artifact named `trace.md`. The command prints that artifact's content hash. `out/trace.html` is the same story in one self-contained page. The filtered call log is written to `out/calls.json`. On Meko Cloud, or if the call-log request fails, trace skips that log and continues.

Promoted memories from this Meko build omit metadata in `memory_get_all`. Rule ids are also read from the memory text and from the decision messages of the session that wrote the memory.

```bash
python -m carryover trace --datapack carryover-demo --out out/trace.md
python -m carryover explain <message-or-memory-id> --datapack carryover-demo
```

`explain` prints one decision, or one lesson, in plain English, including who learned it and who applied it.

## Limitations

- The checker is regex and text over `models/**/*.sql` and `schema.yml`. It is not a SQL parser and it does not run dbt. PRJ-TZ-02 is loaded from `demo/scoring/learned_rules.json` and applies only to models whose source is shop.
- `memory_get_all` returns the newest 20 memories and, on the probed local build, does not include metadata. `init` is idempotent for the seeded standards by rule id in that window and by the rule id prefix stored in the memory text.
- Search quality is Meko's. The offline stub used in unit tests is keyword overlap only, and it is not used by the demo.
- The Meko token is never stored. If it is missing and the URL is local, Carryover runs `meko token` and keeps the value in memory only.

## License

MIT. See [LICENSE](LICENSE).

## Credits and disclosures

AI coding assistants were used to help write and refactor code, tests and documentation, and to script, record and edit the demo video, under the author's direction and review.
