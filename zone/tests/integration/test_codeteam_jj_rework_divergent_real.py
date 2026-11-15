"""Zone integration tests for rework across publication and divergent changes."""

import importlib.util
import os
from pathlib import Path
import subprocess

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
    Path(__file__).resolve().parents[1] / "validation" / "test_codeteam_jj_real.py",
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


def rework_error(box, zone, **kwargs):
    try:
        jj.rework(box.repo, zone, "main", "zone/test", config=box.config, **kwargs)
    except jj.JjError as error:
        return error
    return None


def at_op_runner(op, bound=_real.RUN_BOUND):
    # Every subprocess wait a zone test makes has a deadline that fails naming the command (zone/docs/TESTING.md).
    def run(argv, **kwargs):
        if argv[0] == jj.JJ and "--version" not in argv:
            argv = [argv[0], "--at-op", op, *argv[1:]]
        try:
            return subprocess.run(argv, timeout=bound, **kwargs)
        except subprocess.TimeoutExpired:
            pytest.fail(f"{argv!r} did not return within {bound} s")

    return run


def test_at_op_runner_fails_naming_the_command_past_its_bound():
    run = at_op_runner("unused", bound=0.5)
    with pytest.raises(pytest.fail.Exception) as failed:
        run(["/bin/sleep", "30"], capture_output=True, text=True)
    assert "['/bin/sleep', '30']" in str(failed.value)
    assert "did not return within 0.5 s" in str(failed.value)


def test_concurrent_stale_view_cannot_make_divergent_squash(squash_state):
    box, zone, made = squash_state
    new_main = publish_other(box)
    pre_move_op = box.jj("op", "log", "-n1", "--no-graph", "-T", "id.short(16)")
    moves = jj.move_zones(box.repo, "main", {"zone/test": zone}, config=box.config)
    assert moves["zone/test"].status == "moved"
    (zone / "zone/src/widget.py").write_text("VALUE = 'zone fix'\n")

    error = rework_error(box, zone, message="fixed", run=at_op_runner(pre_move_op))
    visible = commits(box, zone, made.change_id)
    assert len(visible) == 1
    assert box.commit_id(f"{visible[0]}-", cwd=zone) == new_main
    assert error is not None
    assert "main" in str(error) and "moved" in str(error)


def test_serial_window_refuses_then_rework_folds_after_move(squash_state):
    box, zone, made = squash_state
    (zone / "zone/src/widget.py").write_text("VALUE = 'zone fix'\n")
    _real._record(box, zone, "zone/test", "fix")
    new_main = publish_other(box)
    before = snapshot(box, zone, made.change_id)
    error = rework_error(box, zone)
    assert error is not None
    assert all(part in str(error) for part in ("zone/test", made.change_id, made.commit_id, "main", "nothing moved"))
    assert snapshot(box, zone, made.change_id) == before
    moves = jj.move_zones(box.repo, "main", {"zone/test": zone}, config=box.config)
    assert moves["zone/test"].status == "moved"
    result = jj.rework(box.repo, zone, "main", "zone/test", config=box.config)
    assert commits(box, zone, made.change_id) == [result.commit_id]
    assert box.commit_id(f"{result.commit_id}-", cwd=zone) == new_main
    assert box.git("show", f"{result.commit_id}:zone/src/widget.py") == "VALUE = 'zone fix'"


def test_already_divergent_rework_refuses_and_squash_out_is_recorded(squash_state):
    box, zone, made = squash_state
    publish_other(box)
    moves = jj.move_zones(box.repo, "main", {"zone/test": zone}, config=box.config)
    assert moves["zone/test"].status == "moved"
    box.git("push", "origin", f"{made.commit_id}:refs/heads/zone/test")
    box.jj("git", "fetch")
    (zone / "zone/src/widget.py").write_text("VALUE = 'zone fix'\n")
    _real._record(box, zone, "zone/test", "fix")
    before = snapshot(box, zone, made.change_id)
    assert len(before[0]) == 2
    error = rework_error(box, zone)
    assert error is not None
    assert all(part in str(error) for part in (made.change_id, *before[0], "nothing moved"))
    assert isinstance(error, jj.Divergent)
    assert error.change_id == made.change_id
    assert error.commits == tuple(before[0])
    assert snapshot(box, zone, made.change_id) == before
    assert jj.squash_out(box.repo, zone, "main", "zone/test", config=box.config) == made.change_id
    assert snapshot(box, zone, made.change_id) == before


def test_move_zones_fails_divergent_zone_with_nothing_moved(squash_state):
    box, zone, made = squash_state
    publish_other(box)
    moves = jj.move_zones(box.repo, "main", {"zone/test": zone}, config=box.config)
    assert moves["zone/test"].status == "moved"
    box.git("push", "origin", f"{made.commit_id}:refs/heads/zone/test")
    box.jj("git", "fetch")
    # A second publish, so the move below would rebase the zone if it did not stop first.
    box.jj("new", "main", "-m", "a second publish")
    (box.repo / "other/hidden.txt").write_text("a second publish\n")
    box.jj("bookmark", "set", "main", "-r", "@")
    box.jj("new", "main")
    before = snapshot(box, zone, made.change_id)
    assert len(before[0]) == 2
    moves = jj.move_zones(box.repo, "main", {"zone/test": zone}, config=box.config)
    assert moves["zone/test"].status == "failed"
    assert all(part in moves["zone/test"].error for part in (made.change_id, *before[0], "nothing moved"))
    assert snapshot(box, zone, made.change_id) == before
