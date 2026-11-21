from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def module(load_session_module):
    return load_session_module("seed_index", SimpleNamespace(TOOL_DIR=Path("/tool")))


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        pytest.param((0, "/work/tree: seeded from /work/sib (clone)\n", ""), None, id="success"),
        pytest.param((1, "/work/tree: seed failed: boom\n", ""), "seed failed: boom", id="failure"),
        pytest.param((3, "/work/tree: no sibling with an index; it is built on its first query\n", ""),
                     "no sibling with an index; it is built on its first query", id="no-sibling"),
        pytest.param((1, "/work/tree: earlier\n  /work/tree: seed failed: later  \n\n  \n", ""),
                     "seed failed: later", id="last-nonblank"),
        pytest.param((1, "node: oops\n", ""), "node: oops", id="unprefixed"),
        pytest.param((1, "/work/tree2: x\n", ""), "/work/tree2: x", id="different-path"),
        pytest.param((1, "", "first\nsecond\n"), "codeteam-seed-index exited 1: first", id="stderr"),
        pytest.param((1, "  \n", ""), "codeteam-seed-index exited 1", id="exit-code"),
        pytest.param((127, "", "/tool/bin/codeteam-seed-index not found"),
                     "codeteam-seed-index exited 127: /tool/bin/codeteam-seed-index not found", id="missing-executable"),
    ],
)
def test_seed_index(module, result, expected):
    run = Mock(return_value=result)
    assert module.seed_index("/work/tree", run) == expected
    run.assert_called_once_with(["/tool/bin/codeteam-seed-index", "/work/tree"])
