import os
import shutil
import signal
import time
from pathlib import Path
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
from real_requests import real_join_case


@pytest.fixture
def real_case(tmp_path, monkeypatch):
    isolate(monkeypatch, joining, "git", "now")
    repo, ports, team, wuji, request, git = real_join_case(tmp_path, monkeypatch)
    find_tool = ports.find_tool
    monkeypatch.setattr(ports, "find_tool", lambda name: (None, []) if name == "ccting" else find_tool(name))
    return repo, ports, team, request, git


@pytest.fixture(params=["folder-gone", "git-file-gone"])
def stale_tree(real_case, tmp_path, request):
    repo, _, _, _, git = real_case
    scratch = tmp_path / "dan-proof-stale"
    scratch.mkdir()
    tree = scratch / "tree"
    git(repo, "worktree", "add", "--detach", str(tree), "HEAD")
    if request.param == "folder-gone":
        shutil.rmtree(tree)
    else:
        (tree / ".git").unlink()
    listing = git(repo, "worktree", "list", "--porcelain")
    assert str(tree) in listing and "prunable " in listing
    return tree


def test_prove_at_prunes_stale_worktree(real_case, stale_tree, capsys):
    repo, ports, team, _, git = real_case
    answer = None
    error = None
    try:
        answer = prove_at(ports, team, git(repo, "rev-parse", "HEAD"), level="zut", base="HEAD^")
    except (Exception, SystemExit) as exc:
        error = repr(exc)
    assert error is None, (error, capsys.readouterr().err)
    assert answer["exit"] == 0
    assert "dan-proof-" not in git(repo, "worktree", "list", "--porcelain")


def test_join_prunes_stale_worktree(real_case, stale_tree, capsys):
    repo, ports, team, request, git = real_case
    tip = git(request, "rev-parse", "HEAD")
    error = None
    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
    except (Exception, SystemExit) as exc:
        error = repr(exc)
    assert error is None, (error, capsys.readouterr().err)
    assert git(repo, "rev-parse", "zone/app") == tip
    assert "dan-proof-" not in git(repo, "worktree", "list", "--porcelain")


def test_join_proof_sigterm_cleans_worktree(real_case):
    repo, ports, team, request, git = real_case
    observed = []

    def prove(root, *, level, base=None, within=None, env=None):
        is_request = Path(root) == request
        if not is_request:
            handler = signal.getsignal(signal.SIGTERM)
            observed.append(handler)
            if handler != signal.SIG_DFL:
                os.kill(os.getpid(), signal.SIGTERM)
        row = {"test": "tests/unit/test_x.py::test_y", "result_id": "result-1", "outcome": "fail",
               "seconds": 0.0, "answered": True, "disputed": False}
        return {"exit": int(is_request), "inventory": 1, "answered": 1, "ran": 0, "remaining": 0,
                "tests": [row] if is_request else [], "refusal": None, "findings": [], "feedback": []}

    ports.jin = SimpleNamespace(prove=prove)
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


def test_sweep_join_sigterm_cleans_worktree(real_case, monkeypatch):
    repo, ports, team, request, git = real_case
    team.m["land"]["idle_hours"] = 0
    for name in ("prune_queue", "features_due_locked", "clean_idle", "remove_finished_v54_trees",
                 "sweep_cache_shells", "sweep_idle_folders"):
        monkeypatch.setattr(advance, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(advance, "idle_sweep_due", lambda *args, **kwargs: False)
    monkeypatch.setattr(ended, "tool_check", lambda *args, **kwargs: 0)
    observed = []

    def prove(root, *, level, base=None, within=None, env=None):
        is_request = Path(root) == request
        if not is_request:
            handler = signal.getsignal(signal.SIGTERM)
            observed.append(handler)
            if handler != signal.SIG_DFL:
                os.kill(os.getpid(), signal.SIGTERM)
        row = {"test": "tests/unit/test_x.py::test_y", "result_id": "result-1", "outcome": "fail",
               "seconds": 0.0, "answered": True, "disputed": False}
        return {"exit": int(is_request), "inventory": 1, "answered": 1, "ran": 0, "remaining": 0,
                "tests": [row] if is_request else [], "refusal": None, "findings": [], "feedback": []}

    ports.jin = SimpleNamespace(prove=prove)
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


@pytest.mark.parametrize("state", ["killed", "running"])
def test_prove_at_sweeps_dead_proof(real_case, tmp_path, state):
    repo, ports, team, _, git = real_case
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
        listing = git(repo, "worktree", "list", "--porcelain")
        trees = [Path(line.removeprefix("worktree ")) for line in listing.splitlines()
                 if line.startswith("worktree ") and "dan-proof-" in line]
        assert len(trees) == 1
        tree = trees[0]
        if state == "killed":
            os.kill(child, signal.SIGKILL)
            os.waitpid(child, 0)
            reaped = True
        ports.pid = os.getpid()
        assert prove_at(ports, team, commit, level="zut", base=None)["exit"] == 0
        listing = git(repo, "worktree", "list", "--porcelain")
        if state == "killed":
            assert "dan-proof-" not in listing
            assert not tree.parent.exists()
        else:
            assert str(tree) in listing
    finally:
        if not reaped:
            os.kill(child, signal.SIGKILL)
            os.waitpid(child, 0)
        if tree is not None and tree.exists():
            git(repo, "worktree", "remove", "--force", str(tree))
            shutil.rmtree(tree.parent, ignore_errors=True)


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
