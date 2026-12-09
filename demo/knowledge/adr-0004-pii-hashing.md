# ADR-0004: PII hashing

- Status: accepted
- Date: 2026-02-20
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

Analyst sandboxes were cloned from staging. A staging model selected `email` and `phone` "for debugging a duplicate shopper." The clone left the warehouse boundary. The identifiers were not needed for any mart.

## Decision

ORG-SEC-01. In staging output, `email`, `phone`, and `ip_address` appear only as:

```sql
sha256(lower(trim(email))) as email_hash
sha256(lower(trim(phone))) as phone_hash
sha256(lower(trim(ip_address))) as ip_address_hash
```

Normalization is mandatory. Case and surrounding whitespace are not part of the shopper's identity. The algorithm is sha256, not md5 and not sha1. The alias is `<column>_hash`, not `hashed_email` and not `email`.

Raw values remain on the operational source, which staging is allowed to read and is not allowed to publish.

## Consequences

Deduping shoppers uses `email_hash`. Joining orders to shoppers uses `customer_id`. A task that asks for "the customer's email" in a mart is refused or redirected to an operational tool with an access grant. The refusal is a decision trace, not a silent raw select.

## Examples of rejects

- `email`
- `lower(email) as email`
- `sha256(email) as email_hash`
- `sha256(lower(trim(email))) as email` (right expression, wrong alias; the raw name is still the contract break)

## What is not PII under this rule

`customer_id`, `order_id`, `reason` codes, currency codes, and money amounts. Do not hash those. Hashing `order_id` breaks the primary key tests and every join.
