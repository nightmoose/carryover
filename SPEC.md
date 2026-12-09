# Carryover — build spec (v0.1)

**One line:** Carryover is a shared team memory for data-pipeline coding agents, built on Meko. A decision one coding agent learns (in one tool, in one session) is recorded with its reasoning, promoted to the team's collective memory, and applied automatically by a different coding agent in a later session. Every decision is traceable in under two minutes.

Hackathon: ContextCon: Remember Everything (Meko by YugabyteDB). Primary theme "One Memory, Every Coding Agent"; also targets "Best use of shared memory" and the auditability theme ("why did the agent do that?" in 2 minutes). Every part of Meko's context should be used: knowledge base, memory (private -> promoted collective memory), conversations with reasoning + plan (decision traces), artifacts, datapack metrics.

## Hard rules for whoever builds this
- Python 3.11+, **standard library only** at runtime (urllib, json, argparse, hashlib, pathlib, re, subprocess). Tests use pytest (run with `uv run --with pytest pytest -q`).
- No secrets in the repo. The Meko token is only read from the environment (`MEKO_TOKEN`) or, for a local Meko, from the output of the `meko token` command at runtime. Never write it to a file in the repo. MCP config files reference it as an env var.
- MIT license. No company names other than Meko/Yugabyte (the sponsor) and the agent tools (Claude Code, Cursor, Codex). No pricing. No personal names.
- Clearly label the offline test stub as a test double ("OFFLINE STUB — tests only, not Meko").

## Layout
```
carryover/            python package
  meko.py             minimal MCP streamable-HTTP client for Meko (local or Cloud)
  stub.py             OFFLINE STUB in-memory fake of the Meko tools used (tests only)
  standards.py        loads demo/standards.yaml-like rules (use JSON: demo/standards.json)
  check.py            deterministic rule checker for a dbt-style project
  seed.py             'init' implementation
  connect.py          writes per-agent MCP config + agent protocol files into a repo
  trace.py            builds the judge-readable decision story + audit report from Meko data
  bench.py            baseline vs Meko comparison harness
  cli.py              argparse entry point: python -m carryover <cmd>
demo/
  knowledge/          team docs uploaded to the Meko knowledge base (markdown)
  standards.json      layered standards (org / lob / project) seeded as memories
  warehouse/          a small dbt-style project used as the agents' workspace (fixture)
  tasks/              task prompts given to the agents (session1.md, session2.md)
  run_demo.sh         end-to-end demo (real agents, real local Meko)
tests/
README.md  LICENSE  CHANGELOG.md  pyproject.toml  .gitignore
```

## 1. Meko client (carryover/meko.py)
- Config: `MEKO_URL` (default `http://127.0.0.1:7777/mcp`), `MEKO_TOKEN` (if unset and the URL is local, run `meko token` and use its stdout stripped). Cloud: `https://mcp.mekodata.ai/mcp` with a `mko_tkn_` key. Always send `Authorization: Bearer <token>`, `User-Agent: carryover/0.1`, `Accept: application/json, text/event-stream`, `Content-Type: application/json`.
- MCP streamable HTTP: POST `initialize` (protocolVersion "2025-06-18"), keep the `Mcp-Session-Id` response header if present and send it back, send `notifications/initialized`, then `tools/call`. Responses may be plain JSON or SSE (`data:` lines) — handle both.
- `call(tool, **args) -> dict`: returns the parsed tool result. Meko tool results come back as MCP content; if `structuredContent` exists use it, else parse the first text content as JSON when possible, else return {"text": ...}. Raise `MekoError` on JSON-RPC error or `isError: true`.
- Convenience wrappers used by the rest: datapack_list/create/describe/metrics, memory_add/search/get_all/promote, context_search, conversation_create/add_message/list/get, knowledgebase_upload_file (local path; Meko local supports it), knowledgebase_search, artifact_put/get.
- Note from probing local Meko 1.20261207.0: `memory_add` and other tools want a `conversation_id`; create one with `conversation_create` (agent_id, title, datapack_id) first. Read real responses defensively (ids may be under different keys) and keep the raw response in debug output (`CARRYOVER_DEBUG=1`).
- Interface must be swappable with the stub: both implement `call(tool, **args)`.

## 2. OFFLINE STUB (carryover/stub.py)
In-memory implementation of the same `call` interface for the tools above, with naive keyword scoring for searches (score 0..1). Header docstring: "OFFLINE STUB — a test double for unit tests only. It is not Meko and is never used by the demo."

## 3. Demo content
### demo/standards.json — layered standards
List of rules, each: id, layer (org|lob|project), title, text, check (a machine-checkable rule key, or null). At least these checkable rules:
- ORG-SEC-01 PII: columns named email, phone, ip_address must never appear raw in staging output; expose `sha256(lower(trim(col))) as <col>_hash`.
- ORG-SQL-02 No `select *` in models.
- LOB-FIN-01 Money: source amounts are integer cents; staging must expose `<name>_usd` as `cast(<name>_cents as numeric(18,2)) / 100`; never cast money to float/double/real.
- LOB-TIME-01 Timestamps: convert to UTC and suffix `_utc` (`... at time zone 'UTC' as created_at_utc`).
- PRJ-NAME-01 Staging model files are named `stg_<source>__<entity>.sql`.
- PRJ-TEST-01 Every staging model listed in models/staging/schema.yml with `unique` and `not_null` tests on its primary key.
Plus 3-4 non-checkable org rules (code review, commit messages, ADR required for breaking changes).

### demo/knowledge/ — team docs (markdown)
Realistic and substantial (this corpus is what a "stuff everything into the prompt" baseline would send; aim for roughly 25k-40k tokens total across files):
- data-contract-standard.md (the standards above explained, with rationale and examples)
- adr-0001 ... adr-0012 (architecture decision records: warehouse layering, naming, incremental strategy, PII hashing, money handling (ADR-0007: integer cents -> numeric(18,2) USD, never float), timezone policy, testing policy, source freshness, snapshotting, etc.)
- postmortem-2026-10-revenue-100x.md: revenue dashboard 100x too high because a staging model summed `amount_cents` as dollars; fix = ADR-0007 pattern; follow-up: "the same applies to every money column, including refunds".
- lineage.md: source -> staging -> marts map for the shop domain (orders, customers, payments, refunds).
- 2-3 unrelated but realistic docs (on-call runbook, dashboard catalog) so retrieval has to discriminate.
Synthetic, fictional company "Northwind Outfitters" style data; no real people.

### demo/warehouse/ — dbt-style project fixture
- dbt_project.yml, models/sources.yml (source `shop`: orders(order_id, customer_id, amount_cents, currency, created_at), customers(customer_id, email, phone, created_at), refunds(refund_id, order_id, refund_cents, reason, created_at)).
- models/staging/stg_shop__customers.sql — compliant example.
- models/staging/stg_shop__orders.sql — **contains the bug**: exposes `amount_cents as revenue` (or sums it as dollars) and casts to float; session 1 must fix it.
- models/staging/schema.yml with tests for the existing models.
- No refunds model yet; session 2 must add `stg_shop__refunds.sql` + its schema.yml entry.

### demo/tasks/
- session1.md (given to agent A): "The revenue dashboard shows numbers about 100x too high. Fix models/staging/stg_shop__orders.sql." Nothing else about cents/numeric.
- session2.md (given to agent B): "Add a staging model for shop.refunds (models/staging/stg_shop__refunds.sql) and register it in schema.yml." Deliberately says nothing about cents, PII, UTC, or naming.

## 4. Checker (carryover/check.py) — the quality/rework metric
`check(repo_path) -> list[Violation]` (rule_id, file, line, message), pure regex/text over models/**/*.sql and schema.yml, implementing the checkable rules above. Must be deterministic and well tested (both the buggy fixture and fixed versions). CLI: `python -m carryover check demo/warehouse [--json]`, exit code 1 if violations.

## 5. init (carryover/seed.py)
`python -m carryover init --datapack carryover-demo`:
- find or create the datapack (datapack_list query, else datapack_create); set its description via datapack_update.
- upload every demo/knowledge/*.md to the knowledge base (knowledgebase_upload_file with an absolute path for local Meko; poll knowledgebase_document_status until completed when a key is returned). Idempotent: skip files already uploaded (Meko returns already_uploaded).
- add each standards.json rule as a memory (agent_id "carryover-seed", metadata {kind:"standard", layer, rule_id}) and promote them (memory_promote) so they are collective memory. Idempotent via a check with memory_get_all / metadata.
- print a summary.

## 6. connect (carryover/connect.py)
`python -m carryover connect --agent cursor|claude|codex --repo <path> --datapack carryover-demo [--agent-id <id>]` writes into the target repo:
- cursor: `.cursor/mcp.json` -> {"mcpServers":{"meko":{"url": MEKO_URL, "headers":{"Authorization":"Bearer ${env:MEKO_TOKEN}","User-Agent":"carryover/0.1"}}}}
- claude: `.mcp.json` -> {"mcpServers":{"meko":{"type":"http","url": MEKO_URL, "headers":{"Authorization":"Bearer ${MEKO_TOKEN}","User-Agent":"carryover/0.1"}}}}
- codex: print the TOML snippet for ~/.codex/config.toml (do not write outside the repo).
- the agent protocol file (AGENTS.md for cursor/codex, CLAUDE.md for claude) from one template, carryover/templates/protocol.md, filled with datapack name and agent id. The protocol (keep it short and imperative):
  1. Start: conversation_create (agent_id=<id>, title=task title, datapack_id). Then context_search the datapack for the task's topics (e.g. table names, "money", "PII", "naming") BEFORE editing. Read the standards and decisions that come back.
  2. Work: follow every retrieved standard/decision. If unsure, search again.
  3. Decide: for each non-obvious decision, conversation_add_message with input=what you were asked/what you found, output=what you did, reasoning=why (cite memory ids / doc names you relied on), plan=list of steps, metadata={"kind":"decision","files":[...],"rule_ids":[...]}.
  4. Learn: if you discovered something future agents need (a new lesson, not already stored), memory_add it (metadata {"kind":"learning","rule_ids":[...],"source_conversation":<id>}) and memory_promote it so every agent on the team gets it.
  5. Finish: save a short summary of the change as an artifact (artifact_put, filename "<agent-id>-summary.md").
  Never print or store secrets.

## 7. trace (carryover/trace.py) — "explain any decision in 2 minutes"
`python -m carryover trace --datapack carryover-demo --out out/trace.md [--html out/trace.html]`:
- pull conversations (conversation_list then conversation_get with messages), memories (memory_get_all incl. promoted), datapack_metrics.
- render, per session (ordered by time): agent id, task title, the searches/retrievals it logged, each decision message as a card: **Decision**, **Why** (reasoning), **Evidence** (memory ids/docs cited, resolved to their text, and which agent/session originally wrote that memory -> this is the cross-agent provenance line "learned by cursor-grok in session 1, applied by <agent B> in session 2"), **Plan**, **Files**, **Rules**.
- a top "Decision story" summary of at most 10 lines a non-engineer can read: who learned what, who reused it, outcome of the checker before/after.
- an "Audit report" section: counts of decisions, retrievals, memories added/promoted, rules covered, violations before/after (read from out/check-*.json if present).
- also `python -m carryover explain <message-or-memory-id>` prints one decision's chain in plain English.
- save the rendered report to Meko as an artifact (artifact_put) and print the content hash.

## 8. bench (carryover/bench.py) — before/after metric
`python -m carryover bench --task demo/tasks/session2.md --agent-cmd '<template>' --arms none,stuffed,meko --out out/bench.json`
- each arm copies demo/warehouse (state after session 1's fix — take it from a given `--base` dir) into a fresh temp workspace;
  - none: no Meko config, prompt = task only.
  - stuffed: no Meko config, prompt = task + the full text of demo/knowledge + standards.json (the usual "paste the docs" way).
  - meko: `connect` is run for that workspace; prompt = task + "Follow AGENTS.md".
- runs the agent command (template placeholders {prompt_file} {workdir}); parses token usage from the agent's JSON output when present (cursor-agent: usage.inputTokens/outputTokens/cacheReadTokens; claude -p: usage.input_tokens/output_tokens/cache_read_input_tokens) and also records a local estimate of prompt tokens (chars/4) and wall time.
- runs check() on the result; records violations count and rule ids.
- writes JSON + prints a markdown table: arm, violations, input tokens, output tokens, est. prompt tokens, seconds.
- The harness must be testable with a fake agent command (a python script in tests/ that writes a file), no network.

## 9. demo/run_demo.sh
Bash, `set -euo pipefail`, reads the agent CLIs from env vars with defaults:
- AGENT_A_CMD default: cursor agent CLI with model grok-4.7-low-fast (`"$CURSOR_AGENT" -p "$(cat {prompt})" --model grok-4.7-low-fast --output-format json --trust --approve-mcps --force`), AGENT_A_ID=cursor-grok
- AGENT_B_CMD default: `claude -p ... --output-format json --permission-mode acceptEdits --mcp-config .mcp.json` with AGENT_B_ID=claude-code; allow overriding to a second cursor model (e.g. gpt-5.3-codex-low-fast, AGENT_B_ID=cursor-codex) when Claude Code is unavailable.
Steps: check meko is up; init; fresh workspace copy A -> connect agent A -> run session1 -> check -> save out/check-session1.json; copy A's result into workspace B (simulates a teammate pulling main) -> connect agent B -> run session2 -> check -> out/check-session2.json; trace -> out/trace.md; print the decision story. Then (optional flag --bench) run bench for session2 arms.
Print clear section banners (good for terminal recording).

## 10. Tests (tests/)
- checker: buggy fixture -> expected violations; fixed versions -> none; each rule has a positive and a negative test.
- meko client: JSON and SSE response parsing, session-id header round trip, error mapping (use a tiny local http.server in a thread; no network).
- seed/connect/trace/bench against the OFFLINE STUB and a fake agent command.
- One opt-in integration test (`CARRYOVER_LIVE=1`) that talks to a running local Meko: create a temp datapack, memory_add, context_search finds it, conversation with reasoning, cleanup (datapack_delete).

## 11. Docs
- README: what/why (problem: every coding agent and every tool relearns the team's standards; decisions made in one session are lost), how it uses each Meko feature (table), architecture diagram (mermaid), quickstart (local Meko, no account; Cloud optional), demo, the metric table placeholder, auditability (how to read trace.md), limitations, license. Credits and disclosures section with exactly: "AI coding assistants were used to help write and refactor code, tests and documentation, and to script, record and edit the demo video, under the author's direction and review."
- CHANGELOG.md: per change, which tool wrote it.
