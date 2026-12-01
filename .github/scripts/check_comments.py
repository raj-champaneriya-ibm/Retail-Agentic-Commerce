# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Ratchet lint that bans new code comments and docstrings in configured paths.

Exempt: the leading SPDX license header, shebangs, and tool directives such as
``# noqa``, ``# type: ignore``, ``# pyright:`` and Dockerfile parser directives.
See ``docs/adr/0001-no-code-comments.md``.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import subprocess
import sys
import tokenize
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = REPO_ROOT / ".github" / "comment-baseline.json"
DIRECTIVE = re.compile(
    r"#\s*(noqa|type:\s*ignore|pyright:|ruff:|fmt:|isort:|pragma:|syntax=|escape=|check=)"
)
DOCSTRING_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)

CommentLines = dict[int, str]


def license_header_end(lines: list[str]) -> int:
    start = 1 if lines and lines[0].startswith("#!") else 0
    end = start
    while end < len(lines) and lines[end].lstrip().startswith("#"):
        end += 1
    if any("SPDX-" in line for line in lines[start:end]):
        return end
    return start


def python_comments(source: str) -> CommentLines:
    lines = source.splitlines()
    header_end = license_header_end(lines)
    found: CommentLines = {}
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        row = token.start[0]
        if token.type != tokenize.COMMENT or row <= header_end:
            continue
        if not DIRECTIVE.search(token.string):
            found[row] = token.string.strip()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, DOCSTRING_OWNERS) or not node.body:
            continue
        first = node.body[0]
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            end_row = first.end_lineno or first.lineno
            for row in range(first.lineno, end_row + 1):
                found[row] = lines[row - 1].strip()
    return found


def hash_comments(source: str) -> CommentLines:
    lines = source.splitlines()
    header_end = license_header_end(lines)
    return {
        row: line.strip()
        for row, line in enumerate(lines, start=1)
        if row > header_end
        and line.lstrip().startswith("#")
        and not DIRECTIVE.search(line)
    }


def comments_for(path: Path) -> CommentLines | None:
    if path.suffix == ".py":
        return python_comments(path.read_text(encoding="utf-8"))
    if path.name.startswith("Dockerfile") or path.suffix in {".sh", ".dockerfile"}:
        return hash_comments(path.read_text(encoding="utf-8"))
    return None


def tracked_files(paths: list[str]) -> list[Path]:
    output = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", *paths],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [
        REPO_ROOT / rel for rel in output.splitlines() if (REPO_ROOT / rel).is_file()
    ]


def scan(paths: list[str]) -> dict[str, CommentLines]:
    results: dict[str, CommentLines] = {}
    for path in tracked_files(paths):
        comments = comments_for(path)
        if comments:
            results[path.relative_to(REPO_ROOT).as_posix()] = comments
    return results


def print_lines(rel: str, comments: CommentLines) -> None:
    for row, text in sorted(comments.items()):
        print(f"  {rel}:{row}: {text}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--update",
        action="store_true",
        help="Lower the baseline to current counts. Never raises a count.",
    )
    mode.add_argument(
        "--report", action="store_true", help="List every counted comment line."
    )
    mode.add_argument(
        "--add-path",
        metavar="PATH",
        help="Bring PATH under the ratchet, baselining its current comments.",
    )
    args = parser.parse_args(argv)

    config = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    baseline: dict[str, int] = config["files"]

    if args.add_path:
        new_path = args.add_path.rstrip("/")
        if new_path not in config["paths"]:
            config["paths"] = sorted([*config["paths"], new_path])
        added = {rel: len(lines) for rel, lines in scan([new_path]).items()}
        config["files"] = dict(sorted({**added, **baseline}.items()))
        BASELINE_PATH.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        print(f"Added {new_path}: {sum(added.values())} comment lines baselined.")
        return 0

    results = scan(config["paths"])
    counts = {rel: len(lines) for rel, lines in results.items()}

    if args.report:
        for rel in sorted(results):
            print(f"{rel}: {counts[rel]}")
            print_lines(rel, results[rel])
        print(f"Total comment lines: {sum(counts.values())}")
        return 0

    regressions = sorted(rel for rel, n in counts.items() if n > baseline.get(rel, 0))
    if regressions:
        print("Comment ratchet failed: comments added in a comment-free zone.")
        print("Delete them, or move decisions into an ADR under docs/adr/.")
        for rel in regressions:
            print(f"{rel}: {counts[rel]} lines (baseline {baseline.get(rel, 0)})")
            print_lines(rel, results[rel])
        return 1

    if args.update:
        config["files"] = dict(sorted(counts.items()))
        BASELINE_PATH.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        print(f"Baseline updated: {sum(counts.values())} comment lines remain.")
        return 0

    improved = sorted(rel for rel, n in baseline.items() if counts.get(rel, 0) < n)
    if improved:
        print("Comments were removed; lock in the ratchet with:")
        print("  python .github/scripts/check_comments.py --update")
        for rel in improved:
            print(f"{rel}: {counts.get(rel, 0)} lines (baseline {baseline[rel]})")
        return 1

    print(f"Comment ratchet OK: {sum(counts.values())} baselined comment lines.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
