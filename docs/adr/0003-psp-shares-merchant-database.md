---
title: "ADR 0003: PSP shares the merchant database"
description: Why the PSP reads the merchant database and creates its engine lazily
---

## Status

Accepted (backfilled from `src/payment` comments, 2026-12-01)

## Context

`POST /agentic_commerce/delegate_payment` must reject allowances whose
`checkout_session_id` does not exist. In this reference implementation the PSP
and merchant run side by side.

## Decision

* `DATABASE_URL` points the PSP at the same database as the merchant service
  (`sqlite:////data/agentic_commerce.db` in Docker, a shared local file by
  default).
* The PSP validates `allowance.checkout_session_id` by reading the merchant
  `checkout_session` table directly. No PSP table has a foreign key into
  merchant tables.
* The engine is created lazily on first use, so environment-driven settings
  (and test overrides) are read before any connection exists.

## Consequences

* PSP and merchant are coupled at the schema level; a real PSP would call the
  merchant or receive the session in the request.
* Startup ownership of merchant schema and seed data is unresolved (issue #3),
  as is the metadata-wide `create_all` (issue #2).
* Test-only engine reset helpers live in production code (issue #4).
