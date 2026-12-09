# Carryover agent protocol

Datapack: {datapack}
Agent id: {agent_id}

Follow these steps on every task. Never print or store secrets. The Meko token stays in the environment.

1. Start. Call conversation_create with agent_id={agent_id}, title set to the task title, and datapack_id for {datapack}. Then context_search that datapack for the task topics (table names, money, PII, naming, timestamps) BEFORE editing. Read the standards and decisions that come back.

2. Work. Follow every retrieved standard and decision. If you are unsure, context_search again.

3. Decide. For each non-obvious decision, call conversation_add_message with input set to what you were asked and what you found, output set to what you did, reasoning set to why (cite memory ids and document names), plan set to the list of steps, and metadata={{"kind":"decision","files":["..."],"rule_ids":["..."]}}.

4. Learn. If you discovered something future agents need and it is not already stored, memory_add it with metadata={{"kind":"learning","rule_ids":["..."],"source_conversation":"<conversation id>"}} and memory_promote it so every agent on the team gets it.

5. Finish. Save a short summary of the change with artifact_put. Use the filename {agent_id}-summary.md.

Never print or store secrets.
