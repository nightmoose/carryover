# ADR-0012: Breaking changes

- Status: accepted
- Date: 2026-07-10
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

A column rename from `revenue` to `amount_usd` broke a chart that had been hand-wired to the bad name. The rename was correct and the communication was not. Another change altered the grain of a mart from "per order" to "per order per day" inside a file that was still named like a fact table. Reviewers approved it as a refactor.

## Decision

ORG-ADR-01. These are breaking and need an ADR before merge:

- removing or renaming a column that staging or a mart already published
- changing a primary key or a grain
- changing a money definition, a time-zone policy, or a hashing recipe
- changing which day refunds hit net revenue

These are not breaking by themselves:

- adding a contract-compliant column
- adding tests
- fixing a model that never matched the contract (the October `revenue` float column is a bug fix, not a breaking change, even though the bad name goes away). Say that explicitly in the commit message so reviewers do not demand a new ADR for a return to ADR-0007.

The ADR may be a short addition to an existing record. ADR-0007 already covers the money fix. Link it. Do not open ADR-0013 to repeat it.

## Consequences

Commit messages (ORG-GIT-01) state why. "update orders model" is not a reason. "publish amount_usd so daily gross stops reading cents as dollars" is a reason.

Review (ORG-REV-01) is by someone who did not write the patch. An agent session is the author. A second agent or a human reviewer counts. The author approving their own session does not.

## Communication

The dashboard catalog is updated in the same change when a chart's source column renames. The catalog is documentation, not a waiver of the contract.
