"""A divergent real jj squash retains its approval and reports its current copy."""
import importlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only"),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]

_spec = importlib.util.spec_from_file_location("divergent_real_helpers", Path(__file__).with_name("test_codeteam_jj_rework_divergent_real.py"))
_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_helpers)
sandbox = _helpers.sandbox
jj = _helpers.jj
cl = importlib.import_module("land-v55-setup").load_entry("cl_divergent_move_real", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_move_zones_onto_divergent_approval_unchanged(sandbox, capsys):
    box = sandbox
    box.initialize()
    box.jj("bookmark", "create", "zone/test", "-r", "main")
    zone = box.root / "zwt/test"
    zone.parent.mkdir()
    jj.add_zone_folder(box.repo, zone, "zone-test", "zone/test", ["zone"], config=box.config)
    (zone / "zone/src/widget.py").write_text("VALUE = 'zone work'\n")
    _helpers._real._record(box, zone, "zone/test", "zone work")
    made = jj.squash(box.repo, zone, "main", "zone/test", "zone squash", config=box.config)
    team_dir = box.root / "land"
    team_dir.mkdir()
    team = SimpleNamespace(root=box.root, dir=team_dir, repo=box.repo, m={"base": "main"}, v55=True,
                           c=lambda key, default: default, notify=Mock())
    cl.save_approval(team, "test", made.commit_id, "review", None)
    approval = team_dir / "approvals" / f"{made.commit_id}.json"
    before = approval.read_bytes()
    stray = box.root / "stray"
    box.jj("workspace", "add", "--name", "stray", "-r", "main", str(stray))
    _helpers.publish_other(box)
    assert jj.move_zones(box.repo, "main", {"zone/test": zone}, config=box.config)["zone/test"].status == "moved"
    # A child of the hidden pre-move commit makes it visible again: two copies, zone/test on the moved one.
    box.jj("new", made.commit_id, cwd=stray)
    copies = _helpers.commits(box, zone, made.change_id)
    assert len(copies) == 2
    current = box.commit_id("zone/test", cwd=zone)
    other = next(copy for copy in copies if copy != current)

    cl.move_zones_onto(team, "main", ["test"], box.config)

    record = json.loads((team_dir / cl.MOVES_FILE).read_text())["test"]
    output = capsys.readouterr().out
    note = team.notify.call_args.args[2]
    assert approval.read_bytes() == before
    assert sorted(p.name for p in approval.parent.iterdir()) == [approval.name]
    assert "abandon" not in record + output + note
    expected = (f"change {made.change_id} is divergent: current copy {current} (on zone/test), "
                f"other copy {other}; zone/test has moved onto main; tell Orc")
    assert record == "failed: " + expected
    assert output == "zone/test: failed: " + expected + "\n"
    assert note == "move of zone/test failed: " + expected
