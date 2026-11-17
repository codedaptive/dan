import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "seed_index", ROOT / "bin" / "land_v55" / "session" / "seed_index.py"
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(TOOL_DIR=Path("/tool"))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


def test_success_returns_none_and_runs_seed_once(module):
    run = Mock(return_value=(0, "/work/tree: seeded from /work/sib (clone)\n", ""))

    assert module.seed_index("/work/tree", run) is None
    run.assert_called_once_with(["/tool/bin/codeteam-seed-index", "/work/tree"])


def test_seed_failure_removes_worktree_prefix(module):
    run = Mock(return_value=(1, "/work/tree: seed failed: boom\n", ""))

    assert module.seed_index("/work/tree", run) == "seed failed: boom"


def test_no_sibling_reason_is_returned_for_exit_three(module):
    run = Mock(return_value=(3, "/work/tree: no sibling with an index; it is built on its first query\n", ""))

    assert module.seed_index("/work/tree", run) == "no sibling with an index; it is built on its first query"


def test_last_nonblank_stdout_line_is_stripped(module):
    run = Mock(return_value=(1, "/work/tree: earlier\n  /work/tree: seed failed: later  \n\n  \n", ""))

    assert module.seed_index("/work/tree", run) == "seed failed: later"


def test_unprefixed_reason_is_unchanged(module):
    run = Mock(return_value=(1, "node: oops\n", ""))

    assert module.seed_index("/work/tree", run) == "node: oops"


def test_different_path_prefix_is_preserved(module):
    run = Mock(return_value=(1, "/work/tree2: x\n", ""))

    assert module.seed_index("/work/tree", run) == "/work/tree2: x"


def test_empty_stdout_uses_first_stderr_line(module):
    run = Mock(return_value=(1, "", "first\nsecond\n"))

    assert module.seed_index("/work/tree", run) == "codeteam-seed-index exited 1: first"


def test_blank_stdout_and_empty_stderr_use_exit_code(module):
    run = Mock(return_value=(1, "  \n", ""))

    assert module.seed_index("/work/tree", run) == "codeteam-seed-index exited 1"


def test_missing_seed_executable_reports_127_and_stderr(module):
    run = Mock(return_value=(127, "", "/tool/bin/codeteam-seed-index not found"))

    assert module.seed_index("/work/tree", run) == (
        "codeteam-seed-index exited 127: /tool/bin/codeteam-seed-index not found"
    )
