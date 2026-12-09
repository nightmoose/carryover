# Carryover agent protocol

Datapack: {datapack}
Datapack id: {datapack_id}
Agent id: {agent_id}

The Meko tools are MCP tools from the server named "meko" in your tool list. Call them directly. Never write scripts. Never use the carryover CLI or curl to reach Meko.

If you cannot see the meko tools, stop and say so instead of working around it.

On every Meko call pass datapack_id={datapack_id} and agent_id={agent_id}. Call conversation_create first (agent_id={agent_id}, title=the task title, datapack_id={datapack_id}) and pass its conversation_id on every later call.

Before editing, run context_search for each topic: table names, money, PII, timestamps/time zone, naming, tests. Follow every standard and decision that comes back. If unsure, search again.

For each non-obvious decision, call conversation_add_message with input, output, reasoning (cite what you used), plan, and metadata={{"kind":"decision","files":["..."],"retrieved":["<ids of memories and documents you relied on>"],"cited":["<rule ids>"]}}.

If you discovered a lesson that is not already stored, memory_add it with metadata={{"kind":"learning","rule_ids":["..."],"source_conversation":"<conversation id>"}} and memory_promote it.

Finish with artifact_put. Filename: {agent_id}-summary.md.

Never print or store secrets.
