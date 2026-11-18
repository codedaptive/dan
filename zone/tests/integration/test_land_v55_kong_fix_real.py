"""A recorded Kong fix through the real jj and landing boundary."""
import importlib.util
import json
from pathlib import Path
import sys

import pytest

_root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_root / "tests/integration"))
_spec = importlib.util.spec_from_file_location("kong_fix_sandbox", _root / "tests/integration/test_land_v55_real.py")
_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_helpers)
TeamSandbox = _helpers.TeamSandbox
repository_seed = _helpers.repository_seed
pytestmark = _helpers.pytestmark


@pytest.fixture
def sandbox(tmp_path, repository_seed):
    user_config = Path.home() / ".config" / "jj"
    before = _helpers.config_state(user_config)
    try:
        yield TeamSandbox(tmp_path, repository_seed)
    finally:
        assert _helpers.config_state(user_config) == before


def _fold(box: TeamSandbox, change: str, text: str) -> str:
    box.jj("new", change, "-m", "Kong fix")
    (box.repo / "app/a.txt").write_text(text)
    box.jj("squash", "--into", change, "-m", "reviewed app feature")
    return box.commit_id(change)


def test_recorded_fix_is_saved_and_lands(sandbox):
    box = sandbox
    change, reviewed = _helpers.initial_squash(box)
    fixed = _fold(box, change, "reviewed feature\n# corrected documentation\n")
    assert fixed != reviewed
    diff = box.jj("interdiff", "--from", reviewed, "--to", change).stdout
    assert diff.strip()
    box.land("approve", change, reviewed, "--with-fix")
    record = json.loads((box.land_dir / "approvals" / f"{change}.json").read_text())
    assert {k: record[k] for k in ("commit_id", "how", "reviewed", "fix")} == {
        "commit_id": fixed, "how": "review-fix", "reviewed": reviewed, "fix": diff,
    }
    result = box.land("land-change", change)
    assert f"landed {change} " in result.stdout
    assert box.git("show", "integration:app/a.txt").stdout == "reviewed feature\n# corrected documentation\n"


def test_later_code_line_voids_recorded_fix(sandbox):
    box = sandbox
    change, reviewed = _helpers.initial_squash(box)
    fixed = _fold(box, change, "reviewed feature\n# corrected documentation\n")
    box.land("approve", change, reviewed, "--with-fix")
    assert _fold(box, change, "reviewed feature\n# corrected documentation\nextra code\n") != fixed
    result = box.land("land-change", change, expected=3)
    assert result.stderr == f"land-change {change}: changed since its approval at {fixed}; Kong reviews it again\n"


def test_empty_fix_is_refused_without_record(sandbox):
    box = sandbox
    change, reviewed = _helpers.initial_squash(box)
    result = box.land("approve", change, reviewed, "--with-fix", expected=5)
    assert result.stderr == f"approve {change}: no fix since {reviewed}; approve {change} {reviewed}\n"
    assert not (box.land_dir / "approvals" / f"{change}.json").exists()
