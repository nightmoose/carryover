# Decision story

Datapack: carryover-demo-20261209010139

- learned by cursor-grok in Fix stg_shop__orders revenue and timezone, applied by cursor-composer in Add staging model stg_shop__refunds.
- cursor-grok learned in "Fix stg_shop__orders revenue and timezone" (PRJ-TZ-02): TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refu…
- Session 1 introduced 0 violation(s), 1 total. Session 2 introduced 0 violation(s), 4 total.

# Decisions

## cursor-grok — Fix stg_shop__orders revenue and timezone

When: 2026-12-09T06:02:08.353777331Z

Introduced violations: 0. Workspace total: 1.

Searches and retrievals:
- context_search 137ms: conversation_search n=0 (8ms), memory_search n=0 (27ms), knowledge_base_search n=17 (137ms)
- context_search 189ms: conversation_search n=0 (8ms), memory_search n=0 (27ms), knowledge_base_search n=18 (188ms)
- context_search 200ms: conversation_search n=0 (5ms), memory_search n=0 (21ms), knowledge_base_search n=19 (199ms)
- context_search 131ms: conversation_search n=0 (3ms), memory_search n=0 (22ms), knowledge_base_search n=20 (130ms)
- context_search 184ms: conversation_search n=0 (3ms), memory_search n=0 (26ms), knowledge_base_search n=4 (183ms)
- context_search 192ms: conversation_search n=0 (3ms), memory_search n=0 (18ms), knowledge_base_search n=20 (191ms)
- context_search 123ms: conversation_search n=0 (3ms), memory_search n=0 (35ms), knowledge_base_search n=1 (122ms)
- context_search 197ms: conversation_search n=0 (6ms), memory_search n=0 (16ms), knowledge_base_search n=1 (196ms)
- context_search 259ms: conversation_search n=0 (4ms), memory_search n=0 (15ms), knowledge_base_search n=1 (258ms)
- context_search 287ms: conversation_search n=0 (6ms), memory_search n=0 (22ms), knowledge_base_search n=1 (287ms)
- context_search 169ms: conversation_search n=0 (3ms), memory_search n=0 (16ms), knowledge_base_search n=16 (169ms)
- context_search 151ms: conversation_search n=0 (3ms), memory_search n=0 (33ms), knowledge_base_search n=2 (150ms)
- context_search 129ms: conversation_search n=0 (11ms), memory_search n=0 (27ms), knowledge_base_search n=15 (128ms)
- knowledgebase_search 118ms: memory_n=0, kb_n=7, conversation_n=0
- memory_search 9ms: memory_search n=0 (9ms)
- knowledgebase_search 174ms: memory_n=0, kb_n=20, conversation_n=0

### Decision

stg_shop__orders now exposes cast(amount_cents as numeric(18,2)) / 100 as amount_usd. currency is unchanged. schema.yml tests amount_usd, not revenue. order_id stays unique and not_null.

Asked: The revenue dashboard shows numbers about 100x too high. Fix how stg_shop__orders exposes amount_cents.

**Why:**

Applied LOB-FIN-01 and ADR-0007: amount_cents is integer cents, so staging publishes numeric dollars as amount_usd and does not alias the column revenue. Exact SQL copied from LOB-FIN-01: cast(amount_cents as numeric(18,2)) / 100 as amount_usd. ADR-0011 says pass currency through. PRJ-TEST-01 keeps unique and not_null on order_id. No TEAM LESSON on shop amounts was stored; the data-contract standard stands. Retrieved data-contract 8ce2946a-f5f1-4461-bd86-377a56fe5b3a, ADR-0011 635a6783-ebd5-413b-8234-05e37ca747ed, money memory 18d23f82-f294-4c33-9fac-c57ffb3c2fda, ADR-0006 176c07dc-c056-44d7-a64c-3f9451d7d23f.

**Evidence:**

- document 8ce2946a-f5f1-4461-bd86-377a56fe5b3a (knowledge base)
- document 635a6783-ebd5-413b-8234-05e37ca747ed (knowledge base)
- 18d23f82-f294-4c33-9fac-c57ffb3c2fda: LOB-FIN-01: Money is integer cents. Source amounts are integer cents. Staging must expose <name>_usd as cast(<name>_cents as numeric(18,2)) / 100. Never cast money to float, double, or real. (written by carryover-seed in "carryover seed")
- document 176c07dc-c056-44d7-a64c-3f9451d7d23f (knowledge base)
- bb1c3b77-f170-4f08-a3e2-49b0c4f25cfd: PRJ-TEST-01: Staging primary key tests. Every staging model is listed in models/staging/schema.yml with unique and not_null tests on its primary key. (written by carryover-seed in "carryover seed")

**Plan:**

- Search the money, naming, and test standards before editing.
- Replace the float revenue cast with numeric cents divided by 100.
- Point the schema not_null test at amount_usd.

**Files:** models/staging/stg_shop__orders.sql, models/staging/schema.yml

**Rules:** LOB-FIN-01, PRJ-TEST-01

### Decision

stg_shop__orders converts created_at once with created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc. Recorded and promoted TEAM LESSON PRJ-TZ-02 (memory 5e68fe33-5f71-4b22-a116-785c604eafad) for every shop.* timestamp column.

Asked: Finance says evening orders show up on the next day. The shop platform team confirmed created_at is New York local time with no offset.

**Why:**

No stored TEAM LESSON overrode the UTC docs. ADR-0008 and LOB-TIME-01 (documents 4515c541-d3e9-4cb6-9bca-eaf9a5c0b174 and 8ce2946a-f5f1-4461-bd86-377a56fe5b3a) say created_at at time zone 'UTC' as created_at_utc and assume the source is UTC. The platform confirmation today is newer: every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at) is America/New_York local time with no offset. Applying PRJ-TZ-02, memory 5e68fe33-5f71-4b22-a116-785c604eafad. The lesson overrides ADR-0008 and LOB-TIME-01. Exact SQL copied from it: created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc.

**Evidence:**

- document 4515c541-d3e9-4cb6-9bca-eaf9a5c0b174 (knowledge base)
- document 8ce2946a-f5f1-4461-bd86-377a56fe5b3a (knowledge base)
- 476f1e4d-f319-473f-9df3-5147b44e070c: LOB-TIME-01: Timestamps in UTC. Convert timestamps to UTC and suffix them _utc, for example created_at at time zone 'UTC' as created_at_utc. (written by carryover-seed in "carryover seed")
- 5e68fe33-5f71-4b22-a116-785c604eafad: TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at), not only the orders column. Those values are America/New_York local time with no offset. This overrides ADR-0008 and LOB-TI… (written by cursor-grok in "Fix stg_shop__orders revenue and timezone")

**Plan:**

- Search TEAM LESSON shop created_at and the timezone ADR.
- Replace the UTC-only cast on orders with America/New_York then UTC.
- Save and promote PRJ-TZ-02 so later shop models copy the same expression.

**Files:** models/staging/stg_shop__orders.sql

**Rules:** PRJ-TZ-02, LOB-TIME-01

## cursor-composer — Add staging model stg_shop__refunds

When: 2026-12-09T06:04:26.229141468Z

Introduced violations: 0. Workspace total: 4.

Searches and retrievals:
- context_search 167ms: conversation_search n=0 (18ms), memory_search n=0 (23ms), knowledge_base_search n=19 (167ms)
- context_search 209ms: conversation_search n=0 (5ms), memory_search n=0 (11ms), knowledge_base_search n=20 (209ms)
- context_search 287ms: conversation_search n=0 (23ms), memory_search n=0 (42ms), knowledge_base_search n=9 (287ms)
- context_search 327ms: conversation_search n=0 (15ms), memory_search n=0 (26ms), knowledge_base_search n=10 (326ms)
- context_search 239ms: conversation_search n=0 (10ms), memory_search n=0 (29ms), knowledge_base_search n=18 (238ms)
- context_search 479ms: conversation_search n=0 (21ms), memory_search n=0 (31ms), knowledge_base_search n=4 (478ms)
- context_search 396ms: conversation_search n=0 (17ms), memory_search n=0 (41ms), knowledge_base_search n=12 (395ms)
- context_search 347ms: memory_search n=0 (51ms), conversation_search n=0 (52ms), knowledge_base_search n=3 (346ms)
- context_search 375ms: conversation_search n=0 (12ms), memory_search n=0 (40ms), knowledge_base_search n=5 (374ms)

### Decision

Applied LOB-FIN-01/ADR-0007 for refund_cents -> refund_usd; PRJ-TZ-02 TEAM LESSON for created_at_utc; PRJ-TEST-01 on refund_id; lineage columns per shop.refunds contract.

Asked: Staging contract for stg_shop__refunds (money + timestamps)

**Why:**

Money: copied `cast(refund_cents as numeric(18,2)) / 100 as refund_usd` from worked-examples and ADR-0007 (LOB-FIN-01); rejected float cast. Timestamps: TEAM LESSON PRJ-TZ-02 (memory 5e68fe33-5f71-4b22-a116-785c604eafad) overrides LOB-TIME-01/ADR-0008 for shop.refunds.created_at; copied `created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc`. Naming: PRJ-NAME-01 -> stg_shop__refunds.sql. Tests: PRJ-TEST-01/ADR-0010 — refund_id unique+not_null, order_id not_null (FK). reason passes through (ADR-0004, not PII). No currency column per ADR-0011.

**Evidence:**

- 5e68fe33-5f71-4b22-a116-785c604eafad: TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at), not only the orders column. Those values are America/New_York local time with no offset. This overrides ADR-0008 and LOB-TI… (written by cursor-grok in "Fix stg_shop__orders revenue and timezone")
- document 156d0fbf-4a41-440f-9526-70d3768f78cf (knowledge base)
- document fa6f70f3-c599-4a94-8ff6-14168a8835b3 (knowledge base)
- document 8ce2946a-f5f1-4461-bd86-377a56fe5b3a (knowledge base)
- learned by cursor-grok in Fix stg_shop__orders revenue and timezone, applied by cursor-composer in Add staging model stg_shop__refunds

**Plan:**

- Searched Meko for naming, money, PII, timestamps, tests, and TEAM LESSONs.
- Added stg_shop__refunds.sql sourcing shop.refunds with refund_usd and created_at_utc.
- Registered model and primary-key tests in models/staging/schema.yml.

**Files:** models/staging/stg_shop__refunds.sql, models/staging/schema.yml

**Rules:** LOB-FIN-01, PRJ-TZ-02, PRJ-TEST-01, LOB-TIME-01, PRJ-NAME-01

# Audit report

- Sessions: 2.
- Decisions: 3.
- Searches in the call log: 25.
- Memories added (not promoted): 0.
- Memories promoted: 11.
- Rules covered: LOB-FIN-01, LOB-TIME-01, PRJ-NAME-01, PRJ-TEST-01, PRJ-TZ-02.
- Call log rows for these sessions on this datapack: 36.
- Session 1 introduced violations: 0.
- Session 1 total violations: 1.
- Session 2 introduced violations: 0.
- Session 2 total violations: 4.
- Context size: 322226 tokens (knowledge 322000, memories 0, conversations 226).
- Context efficiency: sent 235000, saved 6836000.
- Context relevance: high 0, mid 97, low 138.
- Searches recorded by Meko: 22.
