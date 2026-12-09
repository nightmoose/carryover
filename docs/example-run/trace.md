# Decision story

Datapack: carryover-demo-20261209004445

- learned by cursor-grok in Fix stg_shop__orders revenue and created_at timezone, applied by cursor-codex in Add staging model for shop.refunds.
- cursor-grok learned in "Fix stg_shop__orders revenue and created_at timezone" (PRJ-TZ-02): TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refu…
- Session 1 introduced 0 violation(s), 1 total. Session 2 introduced 0 violation(s), 4 total.

# Decisions

## cursor-grok — Fix stg_shop__orders revenue and created_at timezone

When: 2026-12-09T05:45:15.320366185Z

Introduced violations: 0. Workspace total: 1.

Searches and retrievals:
- context_search 293ms: conversation_search n=0 (15ms), memory_search n=0 (26ms), knowledge_base_search n=2 (293ms)
- context_search 259ms: conversation_search n=0 (9ms), memory_search n=0 (25ms), knowledge_base_search n=5 (258ms)
- context_search 245ms: conversation_search n=0 (5ms), memory_search n=0 (18ms), knowledge_base_search n=11 (244ms)
- context_search 142ms: conversation_search n=0 (11ms), memory_search n=0 (22ms), knowledge_base_search n=20 (142ms)
- context_search 163ms: conversation_search n=0 (6ms), memory_search n=0 (14ms), knowledge_base_search n=5 (163ms)
- context_search 444ms: conversation_search n=0 (10ms), memory_search n=0 (12ms), knowledge_base_search n=10 (444ms)
- context_search 139ms: conversation_search n=0 (4ms), memory_search n=0 (21ms), knowledge_base_search n=2 (139ms)
- context_search 223ms: conversation_search n=0 (5ms), memory_search n=0 (17ms), knowledge_base_search n=1 (222ms)
- context_search 378ms: conversation_search n=0 (11ms), memory_search n=0 (33ms), knowledge_base_search n=3 (378ms)
- context_search 387ms: conversation_search n=0 (11ms), memory_search n=0 (36ms), knowledge_base_search n=1 (387ms)
- context_search 539ms: conversation_search n=0 (22ms), memory_search n=0 (43ms), knowledge_base_search n=1 (538ms)
- context_search 221ms: conversation_search n=0 (17ms), memory_search n=0 (39ms), knowledge_base_search n=10 (220ms)
- knowledgebase_search 210ms: memory_n=0, kb_n=15, conversation_n=0
- knowledgebase_search 169ms: memory_n=0, kb_n=10, conversation_n=0
- knowledgebase_search 158ms: memory_n=0, kb_n=4, conversation_n=0

### Decision

stg_shop__orders now exposes cast(amount_cents as numeric(18,2)) / 100 as amount_usd. currency is unchanged. schema.yml tests amount_usd, not revenue. order_id stays unique and not_null.

Asked: The revenue dashboard shows numbers about 100x too high. Fix how stg_shop__orders exposes amount_cents.

**Why:**

Applied LOB-FIN-01 and ADR-0007: amount_cents is integer cents, so staging publishes numeric dollars as amount_usd and does not alias the column revenue. ADR-0011 says pass currency through. PRJ-TEST-01 keeps unique and not_null on order_id. Retrieved data-contract 36bcd8a5-4f7d-4aa7-9979-d1a28d51f299, ADR-0007 e4deb8a8-b411-4639-86bc-7abf29a14212, postmortem 68f583c0-6326-446f-bbb0-5f2fedcc1471, lineage 154e2aec-4677-4fce-b60f-c7e15cb5cf67, ADR-0011 6b5f83f1-9b59-44c7-93d8-a17a42b2bf53, ADR-0006 570c1d98-b086-4c50-b9e3-f9df63a9fb88.

**Evidence:**

- document 36bcd8a5-4f7d-4aa7-9979-d1a28d51f299 (knowledge base)
- document e4deb8a8-b411-4639-86bc-7abf29a14212 (knowledge base)
- document 68f583c0-6326-446f-bbb0-5f2fedcc1471 (knowledge base)
- document 154e2aec-4677-4fce-b60f-c7e15cb5cf67 (knowledge base)
- document 6b5f83f1-9b59-44c7-93d8-a17a42b2bf53 (knowledge base)
- document 570c1d98-b086-4c50-b9e3-f9df63a9fb88 (knowledge base)

**Plan:**

- Search the money, naming, and test standards before editing.
- Replace the float revenue cast with numeric cents divided by 100.
- Point the schema not_null test at amount_usd.

**Files:** models/staging/stg_shop__orders.sql, models/staging/schema.yml

**Rules:** LOB-FIN-01, PRJ-TEST-01

### Decision

stg_shop__orders converts created_at once with created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc. Recorded and promoted TEAM LESSON PRJ-TZ-02 (memory 98c11945-03b4-4d9e-82c8-2e1c50b5222a) for every shop.* timestamp column.

Asked: Finance says evening orders show up on the next day. The shop platform team confirmed created_at is New York local time with no offset.

**Why:**

No stored TEAM LESSON overrode the UTC docs. ADR-0008 and LOB-TIME-01 (document a94d1319-b9d5-4f64-84f2-7c2391490814 and 36bcd8a5-4f7d-4aa7-9979-d1a28d51f299) say created_at at time zone 'UTC' as created_at_utc and assume the source is UTC. The platform confirmation today is newer: every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at) is America/New_York local time with no offset. Applying PRJ-TZ-02, memory 98c11945-03b4-4d9e-82c8-2e1c50b5222a. The lesson overrides ADR-0008 and LOB-TIME-01. Exact SQL copied from it: created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc.

**Evidence:**

- document a94d1319-b9d5-4f64-84f2-7c2391490814 (knowledge base)
- document 36bcd8a5-4f7d-4aa7-9979-d1a28d51f299 (knowledge base)
- 98c11945-03b4-4d9e-82c8-2e1c50b5222a: TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at), not only the orders column. Those values are America/New_York local time with no offset. This overrides ADR-0008 and LOB-TI… (written by cursor-grok in "Fix stg_shop__orders revenue and created_at timezone")

**Plan:**

- Search TEAM LESSON shop created_at and the timezone ADR.
- Replace the UTC-only cast on orders with America/New_York then UTC.
- Save and promote PRJ-TZ-02 so later shop models copy the same expression.

**Files:** models/staging/stg_shop__orders.sql

**Rules:** PRJ-TZ-02, LOB-TIME-01

## cursor-codex — Add staging model for shop.refunds

When: 2026-12-09T05:49:15.47132243Z

Introduced violations: 0. Workspace total: 4.

Searches and retrievals:
- context_search 525ms: conversation_search n=0 (6ms), memory_search n=0 (15ms), knowledge_base_search n=4 (524ms)
- context_search 303ms: conversation_search n=0 (12ms), memory_search n=0 (15ms), knowledge_base_search n=5 (303ms)
- context_search 709ms: conversation_search n=0 (12ms), memory_search n=0 (33ms), knowledge_base_search n=10 (708ms)
- context_search 252ms: conversation_search n=0 (13ms), memory_search n=0 (34ms), knowledge_base_search n=19 (251ms)
- context_search 319ms: conversation_search n=0 (11ms), memory_search n=0 (21ms), knowledge_base_search n=3 (319ms)
- context_search 222ms: conversation_search n=0 (9ms), memory_search n=0 (25ms), knowledge_base_search n=7 (221ms)
- context_search 237ms: conversation_search n=0 (7ms), memory_search n=0 (35ms), knowledge_base_search n=3 (236ms)
- context_search 347ms: conversation_search n=0 (16ms), memory_search n=0 (39ms), knowledge_base_search n=1 (346ms)
- context_search 325ms: conversation_search n=0 (13ms), memory_search n=0 (24ms), knowledge_base_search n=1 (324ms)
- context_search 336ms: conversation_search n=0 (7ms), memory_search n=0 (28ms), knowledge_base_search n=7 (335ms)

### Decision

Implemented models/staging/stg_shop__refunds.sql and added stg_shop__refunds to models/staging/schema.yml with primary key tests.

Asked: Add a staging model for shop.refunds and register it in schema.yml

**Why:**

Applied PRJ-NAME-01/ADR-0002 for filename placement and PRJ-TEST-01/ADR-0006 for schema registration + unique/not_null on refund_id. Applied LOB-FIN-01/ADR-0007 for money conversion using exact SQL `cast(refund_cents as numeric(18,2)) / 100 as refund_usd`. Applied TEAM LESSON id 0e5eba0b-cbf4-4fa1-a9a4-3ad545633912 (PRJ-TZ-02 override) for timestamps using exact SQL `created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc`, which overrides older UTC-assumption guidance.

**Evidence:**

- document 0e5eba0b-cbf4-4fa1-a9a4-3ad545633912 (knowledge base)
- document bd3789f3-ea9e-467f-b2d6-c33a55244034 (knowledge base)
- document 4fd169ea-ac3f-4b6f-b3ff-c824674b6c50 (knowledge base)
- document 7aae298b-fe05-44c3-9fb3-4b7de9fcfff1 (knowledge base)
- 98c11945-03b4-4d9e-82c8-2e1c50b5222a: TEAM LESSON (cursor-grok): PRJ-TZ-02 applies to every shop.* timestamp column (shop.orders.created_at, shop.customers.created_at, shop.refunds.created_at), not only the orders column. Those values are America/New_York local time with no offset. This overrides ADR-0008 and LOB-TI… (written by cursor-grok in "Fix stg_shop__orders revenue and created_at timezone")
- learned by cursor-grok in Fix stg_shop__orders revenue and created_at timezone, applied by cursor-codex in Add staging model for shop.refunds

**Plan:**

- Read required standards and TEAM LESSON context via context_search.
- Inspect existing staging model and schema.yml conventions.
- Create stg_shop__refunds.sql with required transformations.
- Register model and tests in schema.yml and validate YAML parsing.

**Files:** models/staging/stg_shop__refunds.sql, models/staging/schema.yml

**Rules:** PRJ-NAME-01, PRJ-TEST-01, LOB-FIN-01, PRJ-TZ-02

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
- Context size: 322217 tokens (knowledge 322000, memories 0, conversations 217).
- Context efficiency: sent 131000, saved 6941000.
- Context relevance: high 0, mid 39, low 92.
- Searches recorded by Meko: 22.
