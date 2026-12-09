# Carryover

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

`demo/tasks/session1.md` asks agent A to fix the orders model. It includes the revenue complaint and a second one: evening orders show up on the next day, and the shop platform team confirmed that `created_at` is New York local time with no offset. It does not mention refunds, cents, or the SQL to use. Agent A is expected to record that lesson (rule id PRJ-TZ-02) and promote it. `demo/tasks/session2.md` asks agent B only to add `stg_shop__refunds.sql`. If B applies the lesson, the new model converts `created_at` with `America/New_York` before `UTC`.

`demo/scoring/learned_rules.json` is ground truth for the checker. It is never given to agents and `init` does not upload it.

```bash
bash demo/run_demo.sh
bash demo/run_demo.sh --fresh          # datapack carryover-demo-<timestamp>, empty learnings
bash demo/run_demo.sh --skip-agents    # reuse out/ and only render the trace
bash demo/run_demo.sh --bench          # also compare none, stuffed, and meko on session 2
```

`CURSOR_AGENT` is the cursor agent binary (default `cursor-agent`). Agent A runs that binary with `--approve-mcps` because the session uses Meko. Agent B defaults to Claude Code. Set `AGENT_B_KIND=cursor`, `AGENT_B_ID`, and `AGENT_B_CMD` to use a second Cursor model instead. Both agents run with their working directory set to the workspace. Session A starts from `demo/warehouse`. Session B starts as a copy of A's finished workspace with `.cursor/`, `AGENTS.md`, `CLAUDE.md`, and `.mcp.json` removed, then `connect` writes B's own config. Workspaces live in `out/ws/`.

`python -m carryover check demo/warehouse` exits 1 while the orders money bug and the shop timezone debt are present.

## Metrics

`python -m carryover bench` copies a base workspace (session 1's result) once per arm and runs an agent command. Placeholders are `{prompt_file}` and `{workdir}`.

| arm | what the agent receives |
| --- | --- |
| none | the task only |
| stuffed | the task plus every file in `demo/knowledge/` and `demo/standards.json` |
| meko | the task plus "Follow AGENTS.md", after `connect` writes the protocol |

Violations are the ones the agent introduced: `check --changed-since <base>` keeps violations only in files that are new or differ from the base. The customers UTC cast does not count unless the agent edits that file. Token counts are read from the agent's JSON when it prints cursor-agent `usage.inputTokens` / `outputTokens` / `cacheReadTokens` or Claude `usage.input_tokens` / `output_tokens` / `cache_read_input_tokens`. The estimated prompt size is the prompt length divided by 4. Results are written to `out/bench.json` and `out/bench.md`.

| arm | violations | input tokens | output tokens | est. prompt tokens | seconds |
| --- | --- | --- | --- | --- | --- |
| none |  |  |  |  |  |
| stuffed |  |  |  |  |  |
| meko |  |  |  |  |  |

Fill the table from `out/bench.md` after a run. The command:

```bash
python -m carryover bench \
  --task demo/tasks/session2.md \
  --base out/ws/session-a \
  --agent-cmd '"$CURSOR_AGENT" -p "$(cat {prompt_file})" --model grok-4.7-low-fast --output-format json --trust --approve-mcps --force' \
  --arms none,stuffed,meko \
  --out out/bench.json
```

## Auditability

Read `out/trace.md` from the top. It is meant to take about two minutes.

1. **Decision story.** At most ten short lines. Who learned what, who applied it, and what the checker found after each session. If the datapack has only the seeded standards, this section says "No sessions yet."
2. **Decisions.** One block per session, oldest first. Each decision is a card: what the agent did, why, the evidence (memory text, and who wrote it), the plan, the files, and the rule ids. A line in this shape is the cross-agent link: `learned by cursor-grok in Revenue and evening orders, applied by claude-code in Refunds staging`.
3. **Audit report.** Counts of sessions, decisions, logged retrievals, memories added and promoted, rule ids, checker totals from `out/check-session1.json` and `out/check-session2.json` when those files exist, and the datapack's context size, efficiency, and relevance.

The same report is saved in the datapack as an artifact named `trace.md`. The command prints that artifact's content hash. `out/trace.html` is the same story in one self-contained page.

Provenance is resolved three ways. A later decision's reasoning or metadata names a memory id. A later decision's retrieved context contains a memory written by another agent. Or both sides carry rule id `PRJ-TZ-02`: on the decision message, and on the learning memory when Meko still returns metadata, in the memory text, or on the decision messages of the session that wrote the memory. Promoted memories from this Meko build omit metadata in `memory_get_all`, so the trace uses those other copies of the rule id.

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
