---
title: "ADR 0005: PSP idempotency by request hash"
description: How the PSP detects replays and conflicts for Idempotency-Key requests
---

## Status

Accepted (backfilled from `src/payment` comments, 2026-12-01)

## Context

`delegate_payment` requires an `Idempotency-Key` header. Retries must replay
the original result, while a reused key with a different body is a client bug.

## Decision

* The request fingerprint is SHA-256 of `METHOD:path:body`, where `body` is
  JSON with sorted keys so field order does not change the hash.
* Same key and same fingerprint replays the stored response body.
* Same key and different fingerprint returns 409 `request_not_idempotent`.
* Records persist in the `idempotency_store` table, so replays survive
  restarts and work across workers.

## Consequences

* Records are never expired.
* Check-then-store is not atomic; two concurrent first requests with one key
  can race.
