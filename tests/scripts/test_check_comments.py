# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

import importlib.util
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / ".github/scripts/check_comments.py"

Ratchet = Callable[[dict[str, int], dict[str, int]], Path]


def load_checker() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_comments", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = load_checker()


def test_python_comments_counts_comments_and_docstrings_but_not_exemptions() -> None:
    source = (
        "# SPDX-License-Identifier: Apache-2.0\n"
        "#\n"
        '"""Module docstring."""\n'
        "import os  # noqa: F401\n"
        "x = 1  # explains x\n"
        "# standalone\n"
        "def f() -> None:\n"
        '    """Multi\n'
        '    line."""\n'
        "    y: int = 2  # type: ignore[assignment]\n"
        "    s = '# not a comment'\n"
    )

    assert sorted(checker.python_comments(source)) == [3, 5, 6, 8, 9]


def test_hash_comments_skips_license_header_and_parser_directives() -> None:
    source = (
        "# syntax=docker/dockerfile:1\n"
        "# SPDX-License-Identifier: Apache-2.0\n"
        "FROM python:3.12\n"
        "# Install things\n"
        "RUN true\n"
    )

    assert checker.hash_comments(source) == {4: "# Install things"}


@pytest.fixture
def ratchet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Ratchet:
    baseline_path = tmp_path / "baseline.json"
    monkeypatch.setattr(checker, "BASELINE_PATH", baseline_path)

    def configure(baseline: dict[str, int], current: dict[str, int]) -> Path:
        baseline_path.write_text(json.dumps({"paths": ["src"], "files": baseline}))

        def fake_scan(_paths: list[str]) -> dict[str, dict[int, str]]:
            return {
                rel: dict.fromkeys(range(1, n + 1), "# c") for rel, n in current.items()
            }

        monkeypatch.setattr(checker, "scan", fake_scan)
        return baseline_path

    return configure


def test_ratchet_fails_when_a_file_gains_comments(ratchet: Ratchet) -> None:
    ratchet({"a.py": 2}, {"a.py": 3, "b.py": 1})

    assert checker.main([]) == 1


def test_ratchet_requires_update_to_lock_in_removed_comments(ratchet: Ratchet) -> None:
    baseline_path = ratchet({"a.py": 3, "b.py": 1}, {"a.py": 1})

    assert checker.main([]) == 1
    assert checker.main(["--update"]) == 0
    assert json.loads(baseline_path.read_text())["files"] == {"a.py": 1}
    assert checker.main([]) == 0


def test_update_refuses_to_raise_the_baseline(ratchet: Ratchet) -> None:
    baseline_path = ratchet({"a.py": 1}, {"a.py": 2})

    assert checker.main(["--update"]) == 1
    assert json.loads(baseline_path.read_text())["files"] == {"a.py": 1}


def test_add_path_baselines_new_files_without_raising_existing_ones(
    ratchet: Ratchet,
) -> None:
    baseline_path = ratchet({"a.py": 1}, {"a.py": 5, "new/b.py": 4})

    assert checker.main(["--add-path", "new/"]) == 0
    config = json.loads(baseline_path.read_text())
    assert config["paths"] == ["new", "src"]
    assert config["files"] == {"a.py": 1, "new/b.py": 4}
