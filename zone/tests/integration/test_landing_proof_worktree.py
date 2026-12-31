import os
import shutil
import signal
import time
from types import SimpleNamespace

import pytest

from dan.adapters.term_handlers import term_handlers
from dan.landing.checks.proof import prove_at
from dan.landing.shared.exit_on_term import exit_on_term
from dan.program import landing_commands
from dan.landing.folders import join as joining
from dan.landing.recheck import advance
from dan.landing.review import ended
from dan.testing.landing_jobs import isolate
from dan.program.landing_commands import commands
from real_requests import jin_processes, real_join_case


@pytest.fixture
def real_case(tmp_path, monkeypatch):
    isolate(monkeypatch, joining, "git", "now")
    repo, ports, team, wuji, request, git = real_join_case(tmp_path, monkeypatch)
    find_tool = ports.find_tool
    monkeypatch.setattr(ports, "find_tool", lambda name: (None, []) if name == "ccting" else find_tool(name))
    return repo, ports, team, request, git


def _assert_synced_before_proofs(calls, repo, request, git):
    head, zone_tip = git(request, "rev-parse", "HEAD"), git(repo, "rev-parse", "zone/app")
    proof_root = calls[-1][1]
    assert proof_root.parent.name.startswith("dan-proof-")
    assert [call[:3] for call in calls] == [("sync", request, head), ("prove", request, head),
                                            ("sync", proof_root, zone_tip), ("prove", proof_root, zone_tip)]


def test_join_proof_sigterm_cleans_worktree(real_case, monkeypatch):
    repo, ports, team, request, git = real_case
    observed = []

    def prove(root):
        is_request = root == request
        if not is_request:
            handler = signal.getsignal(signal.SIGTERM)
            observed.append(handler)
            if handler != signal.SIG_DFL:
                os.kill(os.getpid(), signal.SIGTERM)
        row = {"test": "tests/unit/test_x.py::test_y", "result_id": "result-1", "outcome": "fail",
               "seconds": 0.0, "answered": True, "disputed": False}
        return {"exit": int(is_request), "inventory": 1, "answered": 1, "tests": [row] if is_request else []}

    calls = jin_processes(ports, monkeypatch, prove)
    previous = signal.signal(signal.SIGTERM, signal.SIG_DFL)
    exit_code = None
    try:
        try:
            commands(ports)["join"](team, SimpleNamespace(wo="R"))
        except SystemExit as exc:
            exit_code = exc.code
    finally:
        signal.signal(signal.SIGTERM, previous)
    assert observed and observed[0] != signal.SIG_DFL
    assert exit_code == 143
    assert "dan-proof-" not in git(repo, "worktree", "list", "--porcelain")
    _assert_synced_before_proofs(calls, repo, request, git)


def test_sweep_join_sigterm_cleans_worktree(real_case, monkeypatch):
    repo, ports, team, request, git = real_case
    team.m["land"]["idle_hours"] = 0
    for name in ("prune_queue", "features_due_locked", "clean_idle", "remove_finished_v54_trees",
                 "sweep_cache_shells", "sweep_idle_folders"):
        monkeypatch.setattr(advance, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(advance, "idle_sweep_due", lambda *args, **kwargs: False)
    monkeypatch.setattr(ended, "tool_check", lambda *args, **kwargs: 0)
    observed = []

    def prove(root):
        is_request = root == request
        if not is_request:
            handler = signal.getsignal(signal.SIGTERM)
            observed.append(handler)
            if handler != signal.SIG_DFL:
                os.kill(os.getpid(), signal.SIGTERM)
        row = {"test": "tests/unit/test_x.py::test_y", "result_id": "result-1", "outcome": "fail",
               "seconds": 0.0, "answered": True, "disputed": False}
        return {"exit": int(is_request), "inventory": 1, "answered": 1, "tests": [row] if is_request else []}

    calls = jin_processes(ports, monkeypatch, prove)
    previous = signal.signal(signal.SIGTERM, signal.SIG_DFL)
    exit_code = None
    try:
        try:
            advance.queue_maintenance(team, False, 0, 0, ports=ports)
        except SystemExit as exc:
            exit_code = exc.code
    finally:
        signal.signal(signal.SIGTERM, previous)
    assert observed and observed[0] != signal.SIG_DFL
    assert exit_code == 143
    assert "dan-proof-" not in git(repo, "worktree", "list", "--porcelain")
    _assert_synced_before_proofs(calls, repo, request, git)


@pytest.mark.parametrize("state", ["killed", "running"])
def test_prove_at_sweeps_dead_proof(real_case, tmp_path, monkeypatch, state):
    repo, ports, team, _, git = real_case
    parent = tmp_path / "proofs"
    parent.mkdir()
    monkeypatch.setattr(ports, "environment", lambda: {"TMPDIR": str(parent)})
    commit = git(repo, "rev-parse", "HEAD")
    marker = tmp_path / "ready"
    child = os.fork()
    if child == 0:
        try:
            ports.pid = os.getpid()

            def block(*args, **kwargs):
                marker.touch()
                while True:
                    time.sleep(1)

            ports.jin.prove = block
            prove_at(ports, team, commit, level="zut", base=None)
        finally:
            os._exit(0)
    tree = None
    reaped = False
    try:
        deadline = time.monotonic() + 30
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert marker.exists(), "child did not start its proof"
        folders = list(parent.glob("dan-proof-*"))
        assert len(folders) == 1
        tree = folders[0] / "tree"
        assert tree.is_dir()
        assert (tree.parent / "owner.json").is_file()
        assert str(tree) not in git(repo, "worktree", "list", "--porcelain")
        if state == "killed":
            os.kill(child, signal.SIGKILL)
            os.waitpid(child, 0)
            reaped = True
        ports.pid = os.getpid()
        assert prove_at(ports, team, commit, level="zut", base=None)["exit"] == 0
        assert tree.parent.exists() == (state == "running")
    finally:
        if not reaped:
            os.kill(child, signal.SIGKILL)
            os.waitpid(child, 0)
        if tree is not None and tree.parent.exists():
            shutil.rmtree(tree.parent)


@pytest.mark.parametrize("prefix", ["dan-proof-", "dan-tool-check-", "dan-base-reds-", "dan-zit-"])
@pytest.mark.parametrize("age,kept", [(0, True), (48 * 60 * 60, False)], ids=["ownerless-young", "ownerless-old"])
def test_prove_at_sweeps_ownerless_folders(real_case, tmp_path, monkeypatch, prefix, age, kept):
    repo, ports, team, _, git = real_case
    parent = tmp_path / "proofs"
    parent.mkdir()
    monkeypatch.setattr(ports, "environment", lambda: {"TMPDIR": str(parent)})
    folder = parent / (prefix + "orphan")
    (folder / "tree").mkdir(parents=True)
    mtime = ports.clock.now() - age
    os.utime(folder, (mtime, mtime))
    commit = git(repo, "rev-parse", "HEAD")
    assert prove_at(ports, team, commit, level="zut", base=None)["exit"] == 0
    assert folder.exists() is kept


@pytest.mark.parametrize("name", ["validate-run", "promote", "alpha-bisect", "migrate", "g7-run", "land-verdict"])
def test_proof_commands_stop_cleanly(monkeypatch, name):
    ports, team = SimpleNamespace(term_handlers=term_handlers), SimpleNamespace()
    observed = []
    previous = (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP))

    def command(*args, **kwargs):
        observed.append((signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)))

    monkeypatch.setattr(landing_commands, "cmd_" + name.replace("-", "_"), command)
    landing_commands.commands(ports)[name](team, SimpleNamespace())
    assert observed == [(exit_on_term, exit_on_term)]
    assert (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)) == previous
