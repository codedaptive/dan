# codechi:test zit
"""Zone decisions with both file stores. No live jobs or clocks."""
from dan.paths.env_name import env_name
from dan.ports.zone import ZoneRules


def test_queue_packages(rules: ZoneRules, files, record_folder):
    running = {"state": "running", "worktree": str(record_folder), "key": "one a"}
    waiting = {"worktree": str(record_folder), "key": "repo b test-group=unit"}
    for name in ("a", "b"):
        files.ensure_folder(record_folder / name)
    assert not rules.tree_busy([running], waiting)
    files.write_text(record_folder / "Cargo.toml", "[workspace]")
    assert rules.tree_busy([running], waiting)
    assert not rules.tree_busy([running], dict(waiting, worktree="elsewhere"))
    assert rules.lane_rel_path(str(record_folder / "a"), record_folder) == "a"


def test_watch_and_counts(rules: ZoneRules):
    assert rules.hang_settings({"CODETEAM_HANG_WINDOW": "10", "CODETEAM_HANG_CPU_PCT": "3"}) == (10.0, 3.0)
    assert rules.hang_settings({"CCDAN_HANG_WINDOW": "10", "CCDAN_HANG_CPU_PCT": "3"}) == (600.0, 1.0)
    watch = rules.hang_watch(*rules.hang_settings({"CODETEAM_HANG_WINDOW": "10"}), 0)
    watch.output(2)
    watch.sample(9, {123: 0})
    assert watch.hung(10) is None
    assert watch.hung(12)
    timer = rules.build_clock()
    timer.line(2, "Build complete! (1.2s)")
    assert timer.record(4) == {"build_seconds": 1.2}
    assert rules.lane_count_lines(["setup", "3 passed in 0.1s"]) == ["3 passed in 0.1s"]


def test_fallback_answer(rules: ZoneRules, files, record_folder):
    path = record_folder / "job.log"
    answer = "zone-test: PASS at 12:00 already recorded"
    wait = "zone-test: a run is already going in this worktree; waiting for its result"
    assert not rules.log_answered(path)
    files.write_text(path, wait + "\n" + answer)
    assert rules.log_answered(path)
    files.write_text(path, wait + "\r\n" + answer)
    assert not rules.log_answered(path)


def test_kind_entry(rules: ZoneRules):
    env = {"PYTHONPATH": "/project", "PYTEST_ADDOPTS": "-x", env_name("CODETEAM_SESSION"): "private"}
    command, child = rules.child_command(env, "python", "integration", True)
    assert command[0] == "python" and command[1].endswith("/bin/zone-pytest")
    assert command[2:] == ["-q", "-p", "no:cacheprovider", "--codeteam-kind=integration", "-x"]
    assert child == {"PYTHONPATH": "/project"}
    assert rules.child_command(env, "python", "unit", False)[0][:3] == ["python", "-m", "pytest"]
