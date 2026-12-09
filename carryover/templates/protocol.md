# Carryover agent protocol

Datapack: {datapack}
Datapack id: {datapack_id}
Agent id: {agent_id}

The Meko tools are MCP tools from the server named "meko" in your tool list. Call them directly. Never write scripts. Never use the carryover CLI or curl to reach Meko.

If you cannot see the meko tools, stop and say so instead of working around it.

On every Meko call pass datapack_id={datapack_id} and agent_id={agent_id}. Call conversation_create first (agent_id={agent_id}, title=the task title, datapack_id={datapack_id}) and pass its conversation_id on every later call.

Before editing, run context_search for each topic: table names, money, PII, timestamps/time zone, naming, tests. Also run one context_search per source table or column family you will touch, query "TEAM LESSON <source> <column>" (shop created_at, shop amounts, and the rest), and one plain "TEAM LESSON <task keywords>". Follow every standard and decision that comes back. A TEAM LESSON is newer than the stored docs and overrides them when they conflict. If unsure, search again. After reading TEAM LESSON results, restate in your decision reasoning each lesson you are applying and the exact SQL you copied from it.

For each non-obvious decision, call conversation_add_message with input, output, reasoning (cite what you used; name the rule id and id of any TEAM LESSON you applied), plan, and metadata={{"kind":"decision","files":["..."],"retrieved":["<ids of memories and documents you relied on>"],"cited":["<rule ids>"]}}.

If you discovered a lesson that is not already stored, memory_add it and memory_promote it. The memory text MUST start with "TEAM LESSON ({agent_id}): " followed by the rule id (the existing id if this refines one, otherwise a new id PRJ-<TOPIC>-NN), its scope in general terms (every table and column it applies to, e.g. all shop.* timestamp columns, not just the one you touched), what is true, what it overrides, how to apply it, and the exact corrected SQL expression to copy. metadata={{"kind":"learning","rule_ids":["..."],"source_conversation":"<conversation id>"}}.

Finish with artifact_put. Filename: {agent_id}-summary.md.

Never print or store secrets.
