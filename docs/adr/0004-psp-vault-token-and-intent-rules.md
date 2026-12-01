---
title: "ADR 0004: Single-use vault tokens and payment intents"
description: Vault token consumption, amount units, and currency handling in the PSP
---

## Status

Accepted (backfilled from `src/payment` comments, 2026-12-01)

## Context

A delegated vault token authorizes one checkout under an allowance
(`max_amount`, `currency`, `expires_at`). The ACP spec defines the allowance;
the PSP decides how tokens are consumed.

## Decision

* Vault tokens are single-use. A successful payment intent marks the token
  `consumed` in the same commit that stores the intent. Reuse returns 409
  `vault_token_consumed`.
* Amounts are integers in minor units (cents) everywhere.
* Currency is compared case-insensitively and stored lowercase.
* Processing is synchronous: an accepted intent is stored as `completed` with
  `created_at == completed_at`.
* Check order is: not found (404), consumed (409), expired (410), amount over
  allowance (422), currency mismatch (422).

## Consequences

* Partial captures or retries need a new delegated token.
* No `pending` intents exist today, although the enum allows them.
