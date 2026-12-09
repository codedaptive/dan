"""Real jj helpers that test_land_v55_move_divergent_no_rerecord_real.py, test_land_v55_withdraw_divergent_real.py and
test_codeteam_jj_divergent_drop_real.py load: `squash_state`, `publish_other`, `commits` and `snapshot`, with this
module's `sandbox`, `jj` and `_real`. It holds no tests of its own."""

import importlib.util
import os
from pathlib import Path

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]

_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_divergent_sandbox",
    Path(__file__).resolve().parents[1] / "integration" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
sandbox = _real.sandbox
jj = _real.jj_folders


@pytest.fixture
def squash_state(sandbox):
    box = sandbox
    box.initialize()
    box.jj("bookmark", "create", "zone/test", "-r", "main")
    zone = box.root / "zone-folder"
    jj.add_zone_folder(box.repo, zone, "zone-folder", "zone/test", ["zone"], config=box.config)
    (zone / "zone/src/widget.py").write_text("VALUE = 'first work'\n")
    _real._record(box, zone, "zone/test", "first work")
    made = jj.squash(box.repo, zone, "main", "zone/test", "original squash", config=box.config)
    return box, zone, made


def publish_other(box):
    box.jj("new", "main", "-m", "other zone landed")
    (box.repo / "other/hidden.txt").write_text("other zone landed\n")
    box.jj("bookmark", "set", "main", "-r", "@")
    box.jj("new", "main")
    return box.commit_id("main")


def commits(box, zone, change):
    return box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T", 'commit_id ++ "\\n"', cwd=zone).splitlines()


def snapshot(box, zone, change):
    return (
        commits(box, zone, change),
        box.commit_id("zone/test", cwd=zone),
        box.commit_id("@", cwd=zone),
        box.jj("op", "log", "-n1", "--no-graph", "-T", "id", cwd=zone),
    )
