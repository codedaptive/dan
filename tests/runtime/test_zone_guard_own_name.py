import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from zone_guard_own_name import own_name


@pytest.mark.parametrize("rel", [
    ".claude/settings.json",
    ".claude/worktrees/agent-x/file",
    ".ledger.md",
    "cargo-target",
    "cargo-target/debug/build",
    "cargo-targetx",
    ".test-record-0a1b.json",
    ".test-record-337c9962e01e.json",
    ".test-record-preflight-plan.jsonl",
])
def test_own_names_return_true(rel):
    assert own_name(rel) is True


@pytest.mark.parametrize("rel", [
    "",
    "src/main.rs",
    ".claude",
    "sub/.claude/x",
    "sub/.ledger.md",
    ".ledger.md.bak",
    "sub/cargo-target",
    ".test-record-.json",
    ".test-record-0A1B.json",
    ".test-record-0a1b.json.bak",
    ".test-record-0a1g.json",
    "sub/.test-record-0a1b.json",
    ".test-record-preflight-plan.json",
    ".test-record-preflight-plan.jsonl.bak",
    "sub/.test-record-preflight-plan.jsonl",
])
def test_other_names_return_false(rel):
    assert own_name(rel) is False
