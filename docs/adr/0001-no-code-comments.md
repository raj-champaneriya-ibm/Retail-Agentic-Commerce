---
title: "ADR 0001: No code comments; decisions live in ADRs"
description: Ban code comments and docstrings in linted paths and record decisions as ADRs
---

## Status

Accepted (2026-12-01)

## Context

An audit of `src/payment` found 323 comment and docstring lines. Almost all of
them restated the code. A few excused shortcuts, such as an unused auth
parameter or a side-effect import, which then got copied. Some stated false
reasons: one justified seeding merchant tables "for foreign key support" when
no such foreign key exists. Only a handful recorded decisions worth keeping,
and those were scattered across files where nobody would look for them.

## Decision

* Code in linted paths carries no comments or docstrings.
* Non-obvious decisions go in an ADR under `docs/adr/`.
* A comment that excuses a shortcut is deleted and replaced by a tracking issue.
* `.github/scripts/check_comments.py` enforces this as a ratchet against
  `.github/comment-baseline.json`. Each file's count may only go down. CI fails
  when a count rises, and also when a count falls without `--update`, so every
  improvement is locked in.
* Exempt: the leading SPDX license header, shebangs, and tool directives
  (`# noqa`, `# type: ignore`, `# pyright:`, `# ruff:`, `# fmt:`, Dockerfile
  parser directives). Pydantic `Field(description=...)` and FastAPI
  `description=` are API schema data, not comments.
* Repeat the purge on new areas with the `delete-comment` skill
  (`skills/delete-comment/SKILL.md`). It starts with
  `check_comments.py --add-path <path>`, which baselines the area's existing
  comments so partial purges can land incrementally.

## Consequences

* Names, types, and tests carry intent; reviewers reject explanatory comments.
* Removing class docstrings drops the matching JSON-schema `description` from
  the OpenAPI output. Route descriptions that API consumers need move to the
  decorator's `description=`.
* Excuse comments in `src/payment` became issues #1, #2, #3, and #4.
