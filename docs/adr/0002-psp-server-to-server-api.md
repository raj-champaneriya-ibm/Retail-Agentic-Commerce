---
title: "ADR 0002: PSP is a server-to-server API"
description: PSP authentication headers, fail-closed key handling, and CORS policy
---

## Status

Accepted (backfilled from `src/payment` comments, 2026-12-01)

## Context

Only trusted servers call the PSP: the merchant service and the UI's
server-side routes. Browsers never call it directly. Clients differ in how
they send credentials.

## Decision

* Accept the API key as `Authorization: Bearer <key>` or `X-API-Key: <key>`.
  `HTTPBearer(auto_error=False)` lets the `X-API-Key` fallback run when no
  bearer token is present. When both headers are sent, the bearer token wins.
* Missing key returns 401 `missing_api_key`; a wrong key returns 403
  `invalid_api_key`.
* Fail closed: if `PSP_API_KEY` is unset, every authenticated request returns
  500 `configuration_error`. There is no "dev mode" bypass.
* CORS allows all origins only when `DEBUG` is true. Otherwise no origin is
  allowed, because the PSP has no browser clients.

## Consequences

* A misconfigured deployment fails loudly instead of running unauthenticated.
* Adding a browser client requires revisiting the CORS policy.
* Route-level enforcement currently relies on an unused parameter (issue #1).
