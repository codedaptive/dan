# codechi:test zut
import pytest

from dan.buildq.slot.twin_step import twin_step


@pytest.mark.parametrize("beat,action,code", [
    pytest.param(None, "wait", None, id="fresh"),
    pytest.param("no-beat", "end", 75, id="no-beat"),
    pytest.param(float("nan"), "end", 75, id="nan"),
    pytest.param(float("inf"), "end", 75, id="inf"),
])
def test_twin_observe(world, beat, action, code):
    from dan.buildq.slot.twin_observe import twin_observe

    ports = world.ports
    if beat != "no-beat":
        if beat is None:
            beat = ports.clock.now() - 1
        world.write(world.beat, {"beat": beat})
    job = {"ticket": "twin", "state": "running", "pid": 42, "started": ports.clock.now()}
    result = twin_observe(ports, world.q / "twin.json", job, waited=11)
    assert result.action == action
    assert result.code == code


@pytest.mark.parametrize(
    "job,pid_alive,runner_alive,beat_age,waited,stale,start_wait,action,code,tokens",
    [
        pytest.param(
            {"ticket": "20261220-021749-4ad9f8", "state": "done", "exit": 3, "started": 1.0, "pid": 42},
            True, True, 1, 5, 60, 10, "end", 3, ("ccdan slot: twin job", "20261220-021749-4ad9f8", "3"),
            id="twin-done-relays-exit",
        ),
        pytest.param(
            {"ticket": "20261219-221214-54d51b", "state": "running", "exit": None, "started": 1.0, "pid": 42},
            True, False, 120, 30, 60, 10, "wait", None, (),
            id="runner-gone-pid-alive-waits",
        ),
        pytest.param(
            {"ticket": "20261219-221214-54d51b", "state": "running", "exit": None, "started": 1.0, "pid": 42},
            False, False, 120, 30, 60, 10, "end", 75, ("ccdan slot: twin job", "20261219-221214-54d51b", "running", "runner"),
            id="runner-gone-pid-dead",
        ),
    ],
)
def test_twin_step(job, pid_alive, runner_alive, beat_age, waited, stale, start_wait, action, code, tokens):
    result = twin_step(
        job, pid_alive=pid_alive, runner_alive=runner_alive, beat_age=beat_age,
        waited=waited, stale=stale, start_wait=start_wait,
    )
    assert result.action == action
    assert result.code == code
    for token in tokens:
        assert token in result.line


@pytest.mark.parametrize("tool,changes,expected", [
    pytest.param("cargo", {}, True, id="cargo-identical"),
    pytest.param("cargo", {"fingerprint": "head:other"}, True, id="cargo-other-fingerprint"),
    pytest.param("cargo", {"cwd": "/tree/sub"}, False, id="cargo-other-cwd"),
    pytest.param("cargo", {"command": ["cargo", "test"]}, False, id="cargo-other-argv"),
    pytest.param("cargo", {"cwd": None}, False, id="cargo-missing-cwd"),
    pytest.param("cctao", {}, True, id="cctao-same-fingerprint"),
    pytest.param("cctao", {"fingerprint": "head:other"}, False, id="cctao-other-fingerprint"),
    pytest.param("cctao", {"fingerprint": None}, False, id="cctao-no-fingerprint"),
])
def test_twin_match(tool, changes, expected):
    from dan.buildq.twin_match import twin_match

    job = {"tool": tool, "worktree": "/tree", "cwd": "/tree", "command": [tool, "check"],
           "fingerprint": "head:tree"}
    other = job | changes
    if tool == "cctao" and changes.get("fingerprint", "present") is None:
        job["fingerprint"] = None
    if tool == "cargo" and changes.get("cwd", "present") is None:
        del other["cwd"]
    assert twin_match(job, other) is expected


@pytest.mark.parametrize("case", [
    pytest.param("same", id="same-tree"),
    pytest.param("tracked", id="tracked-edit"),
    pytest.param("untracked", id="new-untracked"),
    pytest.param("no-top", id="no-git-top"),
    pytest.param("unborn", id="unborn-head"),
])
def test_tree_fingerprint(ports, case):
    from dan.buildq.slot.tree_fingerprint import tree_fingerprint

    if case == "no-top":
        assert tree_fingerprint(ports) is None
        return
    top = str(ports.cwd)
    ports.git.init(top)
    work = ports.git.working(top)
    work.files["tracked.txt"] = b"original"
    if case == "unborn":
        assert tree_fingerprint(ports) == ":" + ports.git.snapshot_tree(top)
        return
    ports.git.stage(top)
    head = ports.git.commit(top, "initial")
    before = tree_fingerprint(ports)
    assert before == f"{head}:{ports.git.snapshot_tree(top)}"
    if case == "tracked":
        work.files["tracked.txt"] = b"edited"
    elif case == "untracked":
        work.files["new.txt"] = b"new"
    after = tree_fingerprint(ports)
    assert after is not None
    assert (after == before) is (case == "same")

