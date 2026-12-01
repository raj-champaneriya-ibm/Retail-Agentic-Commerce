---
title: Architecture Decision Records
description: Index of architecture decisions for Retail-Agentic-Commerce
---

## Architecture Decision Records

Non-obvious decisions live here instead of in code comments (see ADR 0001).
Each record uses the Context, Decision, Consequences format. Add new records
with the next free number and link them below.

| ADR                                                | Title                                         | Status   |
|----------------------------------------------------|-----------------------------------------------|----------|
| [0001](./0001-no-code-comments.md)                 | No code comments; decisions live in ADRs      | Accepted |
| [0002](./0002-psp-server-to-server-api.md)         | PSP is a server-to-server API                 | Accepted |
| [0003](./0003-psp-shares-merchant-database.md)     | PSP shares the merchant database              | Accepted |
| [0004](./0004-psp-vault-token-and-intent-rules.md) | Single-use vault tokens and payment intents   | Accepted |
| [0005](./0005-psp-idempotency-hashing.md)          | PSP idempotency by request hash               | Accepted |
