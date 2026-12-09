# Decision story

Datapack: carryover-demo-20261209014612

- learned by cursor-grok in Fix stg_shop__orders revenue scale and created_at timezone, applied by cursor-composer in Add stg_shop__refunds staging model.
- cursor-grok learned in "Fix stg_shop__orders revenue scale and created_at timezone" (PRJ-TZ-02): TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refu…
- Session 1 introduced 0 violation(s), 1 total. Session 2 introduced 0 violation(s), 4 total.

# Decisions

## cursor-grok — Fix stg_shop__orders revenue scale and created_at timezone

When: 2026-12-09T06:46:40.34545Z

Introduced violations: 0. Workspace total: 1.

Searches and retrievals:
- context_search 430ms: conversation_search n=0 (16ms), memory_search n=0 (31ms), knowledge_base_search n=14 (429ms)
- context_search 434ms: conversation_search n=0 (11ms), memory_search n=0 (25ms), knowledge_base_search n=18 (433ms)
- context_search 525ms: conversation_search n=0 (9ms), memory_search n=0 (31ms), knowledge_base_search n=2 (525ms)
- context_search 273ms: conversation_search n=0 (4ms), memory_search n=0 (28ms), knowledge_base_search n=20 (272ms)
- context_search 256ms: conversation_search n=0 (4ms), memory_search n=0 (19ms), knowledge_base_search n=2 (255ms)
- context_search 239ms: conversation_search n=0 (6ms), memory_search n=0 (22ms), knowledge_base_search n=1 (238ms)
- context_search 392ms: conversation_search n=0 (3ms), memory_search n=0 (23ms), knowledge_base_search n=3 (391ms)
- context_search 417ms: conversation_search n=0 (8ms), memory_search n=0 (41ms), knowledge_base_search n=1 (416ms)
- context_search 430ms: conversation_search n=0 (3ms), memory_search n=0 (22ms), knowledge_base_search n=1 (429ms)
- context_search 375ms: conversation_search n=0 (9ms), memory_search n=0 (32ms), knowledge_base_search n=0 (375ms)
- context_search 284ms: conversation_search n=0 (3ms), memory_search n=0 (40ms), knowledge_base_search n=2 (284ms)
- knowledgebase_search 402ms: memory_n=0, kb_n=2, conversation_n=0
- memory_search 12ms: memory_search n=0 (12ms)
- knowledgebase_search 271ms: memory_n=0, kb_n=13, conversation_n=0
- context_search 387ms: conversation_search n=0 (7ms), memory_search n=0 (24ms), knowledge_base_search n=1 (383ms)
- context_search 392ms: conversation_search n=0 (13ms), memory_search n=0 (25ms), knowledge_base_search n=9 (391ms)
- context_search 479ms: conversation_search n=0 (7ms), memory_search n=0 (40ms), knowledge_base_search n=6 (478ms)
- knowledgebase_search 578ms: memory_n=0, kb_n=1, conversation_n=0
- knowledgebase_search 611ms: memory_n=0, kb_n=16, conversation_n=0
- knowledgebase_search 619ms: memory_n=0, kb_n=4, conversation_n=0
- knowledgebase_search 283ms: memory_n=0, kb_n=3, conversation_n=0
- knowledgebase_search 348ms: memory_n=0, kb_n=12, conversation_n=0

### Decision

stg_shop__orders now publishes cast(amount_cents as numeric(18,2)) / 100 as amount_usd, passes currency through, and schema.yml tests amount_usd not_null instead of revenue. order_id stays unique and not_null.

Asked: Revenue dashboard numbers are about 100x too high. Fix the amount column in models/staging/stg_shop__orders.sql.

**Why:**

No TEAM LESSON on shop amounts was stored; LOB-FIN-01 and ADR-0007 stand. amount_cents is integer cents, so staging publishes numeric dollars and does not alias the column revenue. Exact SQL copied from LOB-FIN-01 and ADR-0007: cast(amount_cents as numeric(18,2)) / 100 as amount_usd. ADR-0011 passes currency through and forbids a rates join. ADR-0004 says order_id and customer_id are not hashed. PRJ-TEST-01 and ADR-0006 and ADR-0010 keep unique and not_null on order_id. ORG-SQL-02 names every column.

**Evidence:**

- document 40e3ac51-cad3-4936-bf58-3b27a17a4e39 (knowledge base)
- document 57786c0d-bd2c-48be-b55d-c9cfc5407c10 (knowledge base)
- document f5c1bf8b-832a-4943-8727-b88e5fbc30cd (knowledge base)
- document 97dc17e9-dbd2-4c3c-b069-b82cacc68b32 (knowledge base)
- document b4c2aa4f-a81f-43c3-879d-8ac39b9d689c (knowledge base)
- document 5faac673-0aff-4eaa-900b-20e2bbe9da99 (knowledge base)
- document 19807c33-a98e-43f5-831e-fb2dd276263f (knowledge base)
- 4ce8b8b6-920a-417f-ac37-15ac5e5b85e9: ORG-SQL-02: No select star. Models must not use select *. Name every output column. (written by carryover-seed in "carryover seed")

**Plan:**

- Search money, naming, PII, tests, and TEAM LESSON shop amounts.
- Replace the float revenue cast with the numeric cents-to-dollars expression.
- Point the staging schema tests at amount_usd and keep the order_id key tests.

**Files:** models/staging/stg_shop__orders.sql, models/staging/schema.yml

**Rules:** LOB-FIN-01, PRJ-TEST-01, ORG-SQL-02

### Decision

stg_shop__orders converts created_at once with created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc. Recorded and promoted TEAM LESSON PRJ-TZ-02 (memory ae69d509-1c2e-4be4-8897-481b3a6f02a7) for every shop.* timestamp column.

Asked: Finance says evening orders show up on the next day. The shop platform team confirmed created_at is New York local time with no offset.

**Why:**

No stored TEAM LESSON overrode the UTC docs. ADR-0008 and LOB-TIME-01 (documents 508330cf-708b-4e0e-a717-1a9c6ec6a744 and 40e3ac51-cad3-4936-bf58-3b27a17a4e39, memory b7fea879-6856-469f-a5df-d3b007df3a26) say created_at at time zone 'UTC' as created_at_utc and assume the source is UTC. The platform confirmation today is newer: every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at, shop.payments.created_at) is America/New_York local time with no offset. Applying PRJ-TZ-02, memory ae69d509-1c2e-4be4-8897-481b3a6f02a7. The lesson overrides ADR-0008 and LOB-TIME-01. Exact SQL copied from it: created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc.

**Evidence:**

- document 508330cf-708b-4e0e-a717-1a9c6ec6a744 (knowledge base)
- document 40e3ac51-cad3-4936-bf58-3b27a17a4e39 (knowledge base)
- b7fea879-6856-469f-a5df-d3b007df3a26: LOB-TIME-01: Timestamps in UTC. Convert timestamps to UTC and suffix them _utc, for example created_at at time zone 'UTC' as created_at_utc. (written by carryover-seed in "carryover seed")
- ae69d509-1c2e-4be4-8897-481b3a6f02a7: TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at, and shop.payments.created_at), not only the orders column touched in staging. Those values are America/New_York local time w… (written by cursor-grok in "Fix stg_shop__orders revenue scale and created_at timezone")

**Plan:**

- Search TEAM LESSON shop created_at and the timezone ADR.
- Record PRJ-TZ-02 because the New York confirmation is newer than the UTC docs and was not stored.
- Replace the UTC-only cast on orders with America/New_York then UTC.

**Files:** models/staging/stg_shop__orders.sql

**Rules:** PRJ-TZ-02, LOB-TIME-01

## cursor-composer — Add stg_shop__refunds staging model

When: 2026-12-09T06:49:53.61542627Z

Introduced violations: 0. Workspace total: 4.

Searches and retrievals:
- context_search 261ms: conversation_search n=0 (17ms), memory_search n=0 (25ms), knowledge_base_search n=19 (260ms)
- context_search 312ms: conversation_search n=0 (5ms), memory_search n=0 (16ms), knowledge_base_search n=15 (311ms)
- context_search 396ms: conversation_search n=0 (24ms), memory_search n=0 (32ms), knowledge_base_search n=9 (395ms)
- context_search 358ms: conversation_search n=1 (5ms), memory_search n=0 (38ms), knowledge_base_search n=20 (358ms)
- context_search 220ms: conversation_search n=0 (25ms), memory_search n=0 (29ms), knowledge_base_search n=5 (220ms)
- context_search 365ms: conversation_search n=0 (12ms), memory_search n=0 (30ms), knowledge_base_search n=4 (364ms)
- context_search 372ms: conversation_search n=0 (4ms), memory_search n=0 (41ms), knowledge_base_search n=5 (371ms)
- context_search 394ms: conversation_search n=0 (10ms), memory_search n=0 (58ms), knowledge_base_search n=20 (394ms)
- context_search 370ms: conversation_search n=0 (11ms), memory_search n=0 (31ms), knowledge_base_search n=7 (370ms)

### Decision

Created models/staging/stg_shop__refunds.sql and registered in schema.yml per shop.refunds lineage contract.

Asked: Add stg_shop__refunds staging model

**Why:**

Applied PRJ-NAME-01 (stg_shop__refunds.sql in models/staging). LOB-FIN-01 and ADR-0007: cast(refund_cents as numeric(18,2)) / 100 as refund_usd. TEAM LESSON PRJ-TZ-02 (memory ae69d509-1c2e-4be4-8897-481b3a6f02a7) for shop.refunds.created_at overrides LOB-TIME-01/ADR-0008 single UTC cast; used created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc. ADR-0011: no currency column on refunds extract. PRJ-TEST-01: refund_id unique+not_null; order_id, refund_usd, created_at_utc not_null. reason passes through per lineage (not PII per ADR-0004).

**Evidence:**

- document 6e549a38-29ea-4793-a634-6d0f00ce05ed (knowledge base)
- document b6e19b36-a9ee-4f93-a482-a4b3c1d60c03 (knowledge base)
- document 72c72de5-8955-44e1-914a-68c3cb19be60 (knowledge base)
- document dedd558e-742a-4fe2-9b25-4a48ff0bdcfd (knowledge base)
- ae69d509-1c2e-4be4-8897-481b3a6f02a7: TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at, and shop.payments.created_at), not only the orders column touched in staging. Those values are America/New_York local time w… (written by cursor-grok in "Fix stg_shop__orders revenue scale and created_at timezone")
- learned by cursor-grok in Fix stg_shop__orders revenue scale and created_at timezone, applied by cursor-composer in Add stg_shop__refunds staging model

**Plan:**

- Searched Meko for naming, money, time, tests, and refunds lineage.
- Added stg_shop__refunds.sql from shop.refunds with contract columns.
- Registered model and PK/FK tests in models/staging/schema.yml.

**Files:** models/staging/stg_shop__refunds.sql, models/staging/schema.yml

**Rules:** PRJ-NAME-01, LOB-FIN-01, PRJ-TZ-02, LOB-TIME-01, PRJ-TEST-01

# Audit report

- Sessions: 2.
- Decisions: 3.
- Searches in the call log: 31.
- Memories added (not promoted): 0.
- Memories promoted: 11.
- Rules covered: LOB-FIN-01, LOB-TIME-01, ORG-SQL-02, PRJ-NAME-01, PRJ-TEST-01, PRJ-TZ-02.
- Call log rows for these sessions on this datapack: 42.
- Session 1 introduced violations: 0.
- Session 1 total violations: 1.
- Session 2 introduced violations: 0.
- Session 2 total violations: 4.
- Context size: 322212 tokens (knowledge 322000, memories 0, conversations 212).
- Context efficiency: sent 185000, saved 6886000.
- Context relevance: high 0, mid 93, low 92.
- Searches recorded by Meko: 22.
