"""Landing and merge checks use the visible commits of rewritten changes."""
import importlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")
_root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_root / "tests/integration"))
_helpers = setup.load_entry("visible_parents_sandbox", _root / "tests/integration/test_land_v55_real.py", run=None)
TeamSandbox = _helpers.TeamSandbox
repository_seed = _helpers.repository_seed
pytestmark = _helpers.pytestmark
cl = _helpers.cl


@pytest.fixture
def sandbox(tmp_path, repository_seed):
    user_config = Path.home() / ".config" / "jj"
    before = _helpers.config_state(user_config)
    try:
        yield TeamSandbox(tmp_path, repository_seed)
    finally:
        assert _helpers.config_state(user_config) == before


@pytest.mark.parametrize("behind", [pytest.param(False, id="at-base"), pytest.param(True, id="behind-base")])
def test_land_change_refuses_rewritten_approved_squash(sandbox, behind):
    box = sandbox
    change, approved = _helpers.initial_squash(box)
    box.land("approve", change, approved)
    integration = box.commit_id("integration")
    base = integration
    if behind:
        box.jj("new", box.seed, "-m", "advanced base")
        (box.repo / "README.md").write_text("advanced base\n")
        box.jj("bookmark", "set", "main", "-r", "@")
        base = box.commit_id("main")
    positions = box.land_dir / cl.POSITIONS_FILE
    positions.write_text(json.dumps({"refs": {"refs/heads/main": base, "refs/heads/integration": integration}}))
    real_approval = cl.check_landing_approval
    rewritten = []

    def approve_then_rewrite(*args, **kwargs):
        real_approval(*args, **kwargs)
        box.jj("describe", "-r", change, "-m", "reworked squash")
        rewritten.append(box.commit_id(change))

    with patch.object(cl, "check_landing_approval", side_effect=approve_then_rewrite):
        result = box.land("land-change", change, expected=5)
    assert change in result.stderr and rewritten[0] in result.stderr
    assert box.commit_id("integration") == integration
    assert json.loads(positions.read_text())["refs"]["refs/heads/integration"] == integration
    assert box.jj("log", "--no-graph", "-r", f'description("land {change} (zone/app)")',
                  "-T", "commit_id").stdout == ""
    assert not (box.land_dir / cl.LANDING_FILE).exists()
    assert box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T", 'commit_id ++ "\\n"').stdout.splitlines() == rewritten


@pytest.mark.parametrize("conflicted", [pytest.param(False, id="clean"), pytest.param(True, id="conflicted")])
def test_would_merge_hidden_commit_uses_visible_parent(sandbox, conflicted):
    box = sandbox
    change, hidden = _helpers.initial_squash(box)
    if conflicted:
        box.jj("new", box.seed, "-m", "competing edit")
        (box.repo / "app/a.txt").write_text("competing edit\n")
        box.jj("bookmark", "set", "integration", "-r", "@")
    integration = box.commit_id("integration")
    box.jj("describe", "-r", change, "-m", "reworked squash")
    current = box.commit_id(change)
    result = box.land("would-merge", hidden, expected=2 if conflicted else 0)
    outcome = "conflicted\n  app/a.txt\n" if conflicted else "clean\n"
    assert result.stdout == f"would-merge {hidden}: {outcome}"
    assert box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T", 'commit_id ++ "\\n"').stdout.splitlines() == [current]
    assert box.commit_id("integration") == integration
    assert box.jj("log", "--no-graph", "-r", 'description("would-merge check")', "-T", "commit_id").stdout == ""
