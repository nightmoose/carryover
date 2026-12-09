# Access and environments

How Northwind Outfitters separates the operational shop, the warehouse, and local agent work. This document is about where code runs. It is not the column contract.

## Environments

- Local: a developer or a coding agent edits `models/` on a laptop or a workspace copy. The checker runs here before a push. Local Meko, when used, listens on the loopback interface. The token comes from the environment or from the local token command. It is never written into the repo.
- CI: the checker runs again on the proposed change. A red checker blocks merge. CI does not hold shopper extracts.
- Warehouse dev: a refreshed subset of shop extracts, still governed by the same staging contract. Dev is not a place to skip hashing "because it is dev."
- Warehouse prod: the models behind the dashboard catalog. Prod marts read prod staging. They do not read dev.

There is no environment in which `select *` or a float cast of cents is allowed.

## What an agent workspace contains

A demo workspace is a copy of `demo/warehouse` plus the task file. It does not contain production credentials. Connection names, if any, are local profiles. ORG-SEC-02: if a token appears in a diff, the change does not merge, and the token is rotated by the environment owner.

## Grants, in words

- Source extracts: extract job only, plus a break-glass role held by the warehouse lead.
- Staging and marts: analyst role and the BI refresh role. The analyst role can see `email_hash` and cannot see `email`.
- Incident channel: no row-level data. Model names, rule ids, and UTC timestamps only.

## Promoting a model

1. Checker is green on the change.
2. Reviewer is not the author (ORG-REV-01).
3. If the change breaks a column name, a grain, or a mart definition, an ADR is linked (ORG-ADR-01).
4. The commit message says why (ORG-GIT-01).
5. Dev refresh, then a spot check of one order: `amount_usd * 100` matches `amount_cents`.
6. Prod refresh. Watch the daily gross dashboard for one cycle. A 100x jump means stop and read the October postmortem.

## Backups and snapshots

Snapshot policy is ADR-0009. Access to snapshot tables follows the staging grant, because a snapshot of a bad staging model still contains the bad columns. Snapshots are not a side door for raw email.

## Local Meko versus the warehouse

Meko stores team memory: standards, decision traces, knowledge files, artifacts. It does not store the shop extract. Uploading `demo/knowledge` is intentional. Uploading a production extract is not. If a task seems to require pasting raw shopper rows into a memory, stop. Store the rule, not the rows.
