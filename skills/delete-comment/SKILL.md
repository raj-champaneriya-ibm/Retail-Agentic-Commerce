---
name: delete-comment
description: Comment purge workflow for Retail-Agentic-Commerce. Use for /delete-comment, or when asked to audit, categorize, or delete code comments and docstrings in a path, move decisions into ADRs, file issues for hacky code excused by comments, or extend the comment ratchet lint.
---

# Delete Comment

Purge code comments from one path, keep the knowledge that matters, and lock the
result in with the comment ratchet. Policy: `docs/adr/0001-no-code-comments.md`.

## Inputs

* Target path (required), for example `src/merchant/services`. Ask if missing.
* Whether docstrings count as comments (default: yes).
* Where to file issues (default: the repository that `gh repo set-default --view`
  reports). Confirm the target before creating any issue. Forks often have
  issues disabled, and `gh` then silently files on the upstream parent.

## What Counts

* Counted: `#` comments and Python module, class, and function docstrings.
  Hash-comment lines in Dockerfiles and shell scripts are counted too.
* Exempt: the leading SPDX license header, shebangs, and tool directives
  (`# noqa`, `# type: ignore`, `# pyright:`, `# ruff:`, `# fmt:`, Dockerfile
  parser directives).
* Not comments: `Field(description=...)` and route `description=`. These are
  API schema data.
* TypeScript is not supported by the ratchet script. Use an ESLint rule for UI
  paths and record that choice in an ADR first.

## Required Steps

### Step 1: Inventory

1. Run `python .github/scripts/check_comments.py --add-path <target>`. This adds
   the path to `.github/comment-baseline.json` and baselines its current
   comments, so CI stays green while the purge is partial.
2. Run `python .github/scripts/check_comments.py --report` and save the output.
   The total for the target's files is the "before" count.
3. Read every listed file in full. Never classify a comment from its text alone.

### Step 2: Classify Every Comment

Put each comment in exactly one category:

| Category        | Test                                                        | Action                   |
|-----------------|-------------------------------------------------------------|--------------------------|
| Tautology       | Code, names, or types already say it                        | Delete                   |
| Stale           | Describes code, behavior, or reasons that no longer hold    | Delete                   |
| Excuse          | Justifies a shortcut ("unused but required", "for testing") | Delete and file an issue |
| Decision Record | States a non-obvious why that a reader could not infer      | Move into an ADR, delete |

Verify every claim a comment makes. For example, a comment justifying code
"for foreign key support" is Stale or Excuse if no such foreign key exists.

### Step 3: Act

1. Group Decision Records by topic and write or extend ADRs in `docs/adr/`,
   using the next free number and updating `docs/adr/README.md`.
2. File one issue per Excuse with `gh issue create --label refactor`. Each issue
   names the file, quotes the removed comment, and proposes a concrete fix.
   Reference the issue numbers from the related ADR.
3. Delete the comments. Remove whole lines for standalone comments and only
   the comment for trailing ones. Do not change any code behavior.
4. If a route docstring fed the OpenAPI description, keep the consumer-facing
   sentence as the decorator's `description=`.
5. Run `ruff format` and `ruff check` on the target.

### Step 4: Ratchet and Verify

1. Run `python .github/scripts/check_comments.py --update` to lock in the new
   counts. Comments you intentionally leave stay baselined and can only shrink.
2. Run `python .github/scripts/check_comments.py`, `pyright`, and the target's
   tests, following the CI parity commands in `skills/features/SKILL.md`.
3. Diff `app.openapi()` before and after when API modules changed, and report
   what changed.

## Response Format

Report:

* A table of every comment: `file:line`, category, and action taken.
* ADRs created or updated, and issue links.
* Lines shed: before and after totals from `--report`, plus `git diff --stat`.
* Verification commands and results.
