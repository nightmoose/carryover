# Example run (real, local Meko 1.20261207.0)

Dec 9 2026 00:44 ET. Agent A = Cursor CLI, grok-4.7-medium-fast (id cursor-grok). Agent B = Cursor CLI, gpt-5.3-codex-fast (id cursor-codex), starting from a fresh copy of the same repo.
Session 1 fixed the orders model and learned that shop timestamps are New York local time (a fact in no seeded doc). Session 2 added a refunds model and got the conversion right (checker: 0 violations introduced) by retrieving the lesson from Meko.
Files: trace.md / trace.html (the decision story), calls.json (Meko's own call log, filtered), check-session*.json (checker output).
Earlier runs with weaker models (grok-4.7-low-fast / gpt-5.3-codex-low-fast) sometimes skipped or mis-applied the lesson; the trace marks those "not verified". Model quality matters, and the trace shows it.
