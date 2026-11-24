"""A recorded Kong fix through the real jj and landing boundary."""
import importlib
import json
from pathlib import Path
import sys

import pytest

setup = importlib.import_module("land-v55-setup")

_root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_root / "tests/integration"))
_helpers = setup.load_entry("kong_fix_sandbox", _root / "tests/integration/test_land_v55_real.py", run=None)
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


def _approve_fix(box):
    _helpers.commit_request(box, "feature", "app/a.txt", "reviewed feature\n")
    box.land("join", "feature")
    verb, change, reviewed = box.land("squash", "app", "-m", "reviewed app feature").stdout.split()
    assert verb == "squash"
    assert box.commit_id(change) == reviewed
    assert box.commit_id("zone/app") == reviewed
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id(f"{change}-") == box.seed
    box.jj("new", change, "-m", "Kong fix")
    (box.repo / "app/a.txt").write_text("reviewed feature\n# corrected documentation\n")
    fix = box.commit_id("@")
    box.land("approve", change, reviewed, "--with-fix", fix)
    return change, reviewed, fix


def _fold(box, change, fix):
    box.jj("squash", "--from", fix, "--into", change, "-m", "reviewed app feature")
    return box.commit_id(change)


def test_prefold_approval_matches_folded_interdiff_and_lands(sandbox):
    box = sandbox
    change, reviewed, fix = _approve_fix(box)
    record = json.loads((box.land_dir / "approvals" / f"{reviewed}.json").read_text())
    assert record["commit_id"] == reviewed
    assert record["how"] == "review-fix"
    assert record["reviewed"] == reviewed
    assert record["fix"].strip()
    folded = _fold(box, change, fix)
    assert folded != reviewed
    assert record["fix"] == box.jj("interdiff", "--from", reviewed, "--to", change).stdout
    result = box.land("land-change", change)
    assert f"re-recorded {change} {folded} (only the recorded fix since {reviewed})\n" in result.stdout
    assert f"landed {change} " in result.stdout
    assert box.git("show", "integration:app/a.txt").stdout == "reviewed feature\n# corrected documentation\n"


@pytest.mark.parametrize("batch", [False, True], ids=["single", "batch"])
def test_unfolded_fix_holds_and_preserves_approval_bytes(sandbox, batch):
    box = sandbox
    change, reviewed, _ = _approve_fix(box)
    approval = box.land_dir / "approvals" / f"{reviewed}.json"
    before = approval.read_bytes()
    result = box.land("land-change", "--all" if batch else change, expected=3)
    assert result.stderr == f"land-change {change}: held: the fix approved with it at {reviewed} is not folded in yet; fold it into {change}, then land it again\n"
    assert approval.read_bytes() == before
    assert box.git("rev-parse", "integration").stdout.strip() == box.seed


def test_additional_folded_code_voids_approval(sandbox):
    box = sandbox
    change, reviewed, fix = _approve_fix(box)
    _fold(box, change, fix)
    box.jj("new", change, "-m", "extra code")
    (box.repo / "app/a.txt").write_text("reviewed feature\n# corrected documentation\nextra code\n")
    extra = box.commit_id("@")
    _fold(box, change, extra)
    result = box.land("land-change", change, expected=3)
    assert result.stderr == f"land-change {change}: changed since its approval at {reviewed}; Kong reviews it again\n"
