# Changelog

## 0.3.5

- 0.3.5 `carryover/evalset.py` and `python -m carryover eval`: 40 synthetic, labeled provenance cases, a "trust the agent" baseline vs. the real `carryover.trace`, precision/recall per arm and per category, written to `docs/eval/`; found that same-agent self-reuse across sessions was credited as a cross-agent handoff
- 0.3.5 `carryover/trace.py`: fixed the self-reuse gap the eval suite found -- `_provenance_line` now credits a handoff only when the applying agent differs from the learning agent, not just a different session; same agent in a later session prints `not verified: learned and applied by the same agent (<agent>) in a later session`. After the fix: after-arm precision/recall 100.0%/100.0% (was 84.2%/100.0%), zero findings in `docs/eval/provenance-eval.md`
- 0.3.5 `carryover/judge.py` and `python -m carryover judge`: offline, no-login, six-scenario walkthrough of the stakes, the checker, a replay of the recorded verified run, honest-provenance refusals, the measured eval numbers, and one decision explained end to end
- 0.3.5 README: leads with the honest-provenance guarantee and the Northwind Outfitters / Priya stakes, adds Judge Mode and Evaluation sections and a step-to-Meko-feature table
- 0.3.5 docs/submission-v2-draft.md: draft ContextCon writeup covering the same ground, for review before submission

## 0.3.4

- 0.3.4 docs: results of the session 2 three-arm bench (n=3), with violation counts and mean tokens and seconds

## 0.3.3

- 0.3.3 a TEAM LESSON states its scope in general terms, reuses or invents a PRJ-<TOPIC>-NN rule id, and includes the exact SQL to copy, and decision reasoning restates each applied lesson and that SQL

## 0.3.2

- 0.3.2 the protocol makes a promoted TEAM LESSON searchable by source column and overriding when it conflicts with stored docs, and trace counts a knowledge-base hit as that lesson's provenance

## 0.3.1

- 0.3.1 each workspace is its own git repo at a shared `workspace start` commit so cursor-agent loads the meko MCP config, and the protocol says to stop when those tools are missing

## 0.3.0

- 0.3.0 honest provenance, datapack UUID in the agent protocol, parallel pristine workspaces, and the local Meko call log

## 0.2.0

- 0.2.0 trace, explain, bench, the demo runner, and the shop timezone lesson (PRJ-TZ-02)

## 0.1.0

- 0.1.0 initial scaffold
