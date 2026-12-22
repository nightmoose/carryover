# Provenance eval

40 synthetic, labeled cases. Deterministic: re-running `python -m carryover eval` produces the same numbers.

## Caveats

- All cases are synthetic, generated in Python; none involve a live coding agent or a Meko server.
- The 'before' baseline is a simple text/metadata scan defined in this module for comparison; it is not a real product and is not shipped as a feature.
- This measures whether the provenance line in carryover.trace is credited correctly against a hand-labeled ground truth, not end-to-end agent behavior.

## Summary by arm

| arm | credited | false credits | missed true handoffs | precision | recall |
| --- | --- | --- | --- | --- | --- |
| before (trust the agent's claim) | 37 | 24 | 3 | 35.1% | 81.2% |
| after (carryover trace) | 16 | 0 | 0 | 100.0% | 100.0% |

## By category

| category | label | n | before credited | after credited |
| --- | --- | --- | --- | --- |
| unverified_call_log_unavailable | unverified | 3 | 3/3 | 0/3 |
| unverified_cited_no_search_hits | unverified | 3 | 3/3 | 0/3 |
| unverified_never_searched | unverified | 3 | 3/3 | 0/3 |
| unverified_no_citation | unverified | 3 | 3/3 | 0/3 |
| unverified_output_only_claim | unverified | 3 | 3/3 | 0/3 |
| unverified_same_agent_self_reuse | unverified | 3 | 3/3 | 0/3 |
| unverified_wrong_datapack | unverified | 3 | 3/3 | 0/3 |
| unverified_wrong_lesson_cited | unverified | 3 | 3/3 | 0/3 |
| verified_lesson_chunk_alias | verified | 3 | 0/3 | 3/3 |
| verified_memory_id_citation | verified | 4 | 4/4 | 4/4 |
| verified_memory_search_retrieval | verified | 3 | 3/3 | 3/3 |
| verified_rule_id_in_reasoning | verified | 3 | 3/3 | 3/3 |
| verified_team_lesson_kb_bucket | verified | 3 | 3/3 | 3/3 |

## Findings

- None: every case's carryover.trace credit matched its ground-truth label.
