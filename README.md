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
| Artifacts | The agent writes a short change summary with `artifact_put`. The trace report will be stored the same way. |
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

`demo/warehouse` is a small dbt-style shop project for the fictional retailer Northwind Outfitters. `models/staging/stg_shop__orders.sql` exposes `amount_cents` as `revenue` through a float cast, which makes a revenue dashboard about 100 times too high. `demo/tasks/session1.md` asks one agent to fix that file and does not mention cents. `demo/tasks/session2.md` asks a second agent to add `stg_shop__refunds.sql` and does not mention cents, PII, UTC, or the naming rule. The standards and the October 2026 postmortem live in the datapack so the second agent can reuse what the first one learned.

`python -m carryover check demo/warehouse` exits 1 while that orders bug is present.

`trace`, `explain`, and `bench` are reserved subcommands. In this scaffold they print `not implemented yet`.

## Metrics

Placeholder for the baseline-versus-Meko comparison (`none`, `stuffed`, `meko`):

| arm | violations | input tokens | output tokens | est. prompt tokens | seconds |
| --- | --- | --- | --- | --- | --- |
| none |  |  |  |  |  |
| stuffed |  |  |  |  |  |
| meko |  |  |  |  |  |

`stuffed` is the usual approach: paste `demo/knowledge/` and `demo/standards.json` into the prompt. `meko` connects the workspace and tells the agent to follow the protocol file.

## Auditability

`python -m carryover trace --datapack carryover-demo --out out/trace.md` will render a decision story a non-engineer can read in a few lines: who learned what, who reused it, and what the checker reported before and after. Under that, each session is a card with the decision, the why (reasoning), the evidence (memory ids and doc names, resolved to text, plus which agent and session wrote the memory), the plan, the files, and the rule ids. The provenance line is the point: a lesson learned by one agent in session 1 and applied by another agent in session 2. `python -m carryover explain <message-or-memory-id>` will print one chain in plain English. The trace command is not implemented yet; this is the shape of `out/trace.md`.

## Limitations

- The checker is regex and text over `models/**/*.sql` and `schema.yml`. It is not a SQL parser and it does not run dbt.
- `memory_get_all` returns the newest 20 memories. `init` is idempotent for the seeded standards by rule id in that window and by the rule id prefix stored in the memory text.
- Search quality is Meko's. The offline stub used in unit tests is keyword overlap only, and it is not used by the demo.
- `trace`, `explain`, and `bench` are stubs in this version.
- The Meko token is never stored. If it is missing and the URL is local, Carryover runs `meko token` and keeps the value in memory only.

## License

MIT. See [LICENSE](LICENSE).

## Credits and disclosures

AI coding assistants were used to help write and refactor code, tests and documentation, and to script, record and edit the demo video, under the author's direction and review.
