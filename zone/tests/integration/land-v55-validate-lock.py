"""The validation clone stays on one commit until its run finishes."""
import fcntl
import importlib
import json
import multiprocessing
import shlex
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_validate_lock", register=True)
COMMIT = "a" * 40
TIER = {"host": "test", "path": "clone", "suite": "test"}


@pytest.fixture
def team(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\nv55 = true\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    return team


@pytest.mark.parametrize("command", ["validate-run", "alpha-bisect", "alpha-install", "migrate"])
def test_clone_commands_hold_validate_lock(command, team, monkeypatch):
    lock_path = team.dir / "validate.lock"
    calls = []

    def clone_step(*args, **kwargs):
        calls.append(True)
        with lock_path.open("a+") as lock:
            with pytest.raises(BlockingIOError):
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if command == "validate-run":
            return {"result": "pass"}, None
        if command == "alpha-install":
            return None
        return {"hash": COMMIT, "result": "pass", "time": "now"}

    monkeypatch.setattr(cl, "alpha_cfg", lambda team: TIER)
    if command == "validate-run":
        monkeypatch.setattr(cl, "drive_buildq_restart", lambda team: None)
        monkeypatch.setattr(cl, "runner_restart", lambda *args: False)
        monkeypatch.setattr(cl, "due_validation", lambda team: (TIER, COMMIT))
        monkeypatch.setattr(cl, "run_validation_tick", clone_step)
        cl.cmd_validate_run(team, SimpleNamespace(once=True))
    elif command == "alpha-bisect":
        monkeypatch.setattr(cl, "landings", lambda team: [(COMMIT, "wo", "app")])
        monkeypatch.setattr(cl, "out", lambda *args: "")
        monkeypatch.setattr(cl, "check_at", clone_step)
        cl.cmd_alpha_bisect(team, SimpleNamespace(hash=COMMIT))
    elif command == "alpha-install":
        monkeypatch.setattr(cl, "install_land_check", clone_step)
        cl.cmd_alpha_install(team, SimpleNamespace())
    else:
        monkeypatch.setattr(cl, "v2_layout", lambda team: ("exchange", "", {}, []))
        monkeypatch.setattr(cl, "out", lambda *args: COMMIT)
        monkeypatch.setattr(cl, "check_at", clone_step)
        with pytest.raises(SystemExit) as exit_code:
            cl.cmd_migrate(team, SimpleNamespace(step="check"))
        assert exit_code.value.code == 0

    assert calls
    with lock_path.open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(lock, fcntl.LOCK_UN)


def test_alpha_install_waits_for_validation(team, monkeypatch):
    started = threading.Event()
    moved = threading.Event()
    errors = []
    monkeypatch.setattr(cl, "alpha_cfg", lambda team: TIER)
    monkeypatch.setattr(cl, "install_land_check", lambda *args: moved.set())

    def install():
        started.set()
        try:
            cl.cmd_alpha_install(team, SimpleNamespace())
        except BaseException as error:
            errors.append(error)

    with (team.dir / "validate.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        thread = threading.Thread(target=install, daemon=True)
        thread.start()
        assert started.wait(10)
        moved_while_locked = moved.wait(2)
        fcntl.flock(lock, fcntl.LOCK_UN)
    thread.join(10)
    assert not moved_while_locked
    assert not thread.is_alive()
    assert not errors
    assert moved.is_set()


def test_validate_run_check_at_does_not_reacquire_lock(team, monkeypatch):
    monkeypatch.setattr(cl, "drive_buildq_restart", lambda team: None)
    monkeypatch.setattr(cl, "runner_restart", lambda *args: False)
    monkeypatch.setattr(cl, "due_validation", lambda team: (TIER, COMMIT))
    monkeypatch.setattr(cl, "git", lambda *args, **kwargs: SimpleNamespace(returncode=0))
    monkeypatch.setattr(cl, "ensure_land_check", lambda *args: None)
    monkeypatch.setattr(cl, "run_land_check", lambda *args, **kwargs: {"result": "pass", "time": "now"})
    monkeypatch.setattr(cl, "promote_validated", lambda *args: None)
    context = multiprocessing.get_context("fork")
    result = context.Queue()

    def run():
        row = cl.cmd_validate_run(team, SimpleNamespace(once=True))
        result.put((row["commit"], row["result"]))

    process = context.Process(target=run)
    process.start()
    process.join(15)
    completed = not process.is_alive()
    if not completed:
        process.terminate()
        process.join(10)
    assert completed, "check_at blocked under the runner's lock"
    assert process.exitcode == 0
    assert result.get(timeout=5) == (COMMIT, "pass")


@pytest.mark.parametrize("case", ["pass", "repeat", "fail", "no-release"])
def test_validation_requests_release(tmp_path, monkeypatch, case):
    land = setup.land_module(monkeypatch, tmp_path, "cl_validate_release")
    notices = tmp_path / "notices"
    notify = f"printf '%s\\t%s\\t%s\\n' {{to}} {{kind}} {{text}} >> {shlex.quote(str(notices))}"
    extra = f'release = {str(case != "no-release").lower()}\nnotify = {json.dumps(notify)}\n'
    with setup.v55_team(tmp_path, land, land_extra=extra) as team:
        team.manifest.write_text('base = "develop"\n' + team.manifest.read_text()
                                 + '\n[[assistants]]\nname = "Backporter"\n')
        team = land.Team(team.manifest)
        commit = setup.git_out(team.repo, "rev-parse", "HEAD")
        setup.git_out(team.repo, "branch", "develop", commit)
        tier = {"local": True, "host": "local", "path": str(tmp_path / "validate"),
                "suite": "false" if case == "fail" else "true", "toolchain": ["true"]}
        row, _ = land.run_validation_tick(team, tier, commit)
        assert row["result"] == ("fail" if case == "fail" else "pass"), row
        if case == "repeat":
            row, _ = land.run_validation_tick(team, tier, commit)
            assert row["result"] == "pass", row
        deadline = time.monotonic() + 2
        while case in ("pass", "repeat") and not notices.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        lines = notices.read_text().splitlines() if notices.exists() else []
        requests = [line.split("\t", 2) for line in lines if line.startswith("Backporter\tREQUEST\t")]
        if case in ("pass", "repeat"):
            assert len(requests) == 1
            assert commit in requests[0][2] and "release" in requests[0][2]
        else:
            assert requests == []
