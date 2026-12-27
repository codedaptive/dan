"""Wire real and in-memory Wuji into the same scenarios."""
import json
import os
import shutil
import socket
import time
from pathlib import Path

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.adapters.wuji import Wuji
from dan.contracts.program.repo import checkout, commit, executable, git
from dan.contracts.test_wuji import land_approved
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.wuji import FakeWuji
from dan.testing.wujiflow import history_store



HISTORIES = ["ccwuji", "memory", "linked"]


def installed_wuji(binary):
    return Wuji(ProcAdapter(), LocalFiles(), SystemClock(), binary=binary, env=os.environ)


@pytest.fixture(scope="session")
def wuji_seed(tmp_path_factory, git_seed):
    installed = Path.home() / ".local/bin/ccwuji"
    binary = executable(str(installed) if installed.is_file() else "ccwuji")
    with pytest.MonkeyPatch.context() as patch:
        repo = checkout(git_seed, tmp_path_factory.mktemp("wuji"), patch)
        for zone in ("a", "b"):
            (repo / zone).mkdir()
            (repo / zone / "file").write_text("base")
        commit(repo)
        for name in ("zone/a", "zone/b", "integration"):
            git(repo, "branch", name)
        git(repo, "switch", "--detach")
    return binary, repo


def _real(seed, tmp_path, patch):
    binary, template = seed
    repo = checkout(template, tmp_path, patch)
    return installed_wuji(binary), repo, lambda folder, path, text: (folder / path).write_text(text)


def _linked(tmp_path):
    clock, repo = FakeClock(), tmp_path / "repo"
    store = FakeGit(clock, files=FakeFiles(repo, clock=clock))
    store.init(str(repo))
    w = history_store(store, repo, {"a/file": "base", "b/file": "base"})
    return w, repo, w.write


def _history(request, tmp_path, monkeypatch, *, configure=False):
    if request.param == "ccwuji":
        seed = request.getfixturevalue("configured_seed" if configure else "wuji_seed")
        return _real(seed, tmp_path, monkeypatch)
    if request.param == "linked":
        history = _linked(tmp_path)
    else:
        w = FakeWuji(FakeClock(), {"a/file": "base", "b/file": "base"})
        history = w, tmp_path / "repo", w.write
    if configure:
        _initialize(history)
    return history


@pytest.fixture(params=["ccwuji", "linked"])
def guard_repo(request, tmp_path, monkeypatch):
    w, repo, _ = _history(request, tmp_path, monkeypatch)
    return w, repo, w.git.filesystem if request.param == "linked" else w.files


@pytest.fixture(params=HISTORIES)
def history(request, tmp_path, monkeypatch):
    return _history(request, tmp_path, monkeypatch)


def _initialize(history):
    w, repo, _ = history
    w.initialize(repo, "main", "integration", {"a": ["a"], "b": ["b"]})


@pytest.fixture(scope="session")
def configured_seed(tmp_path_factory, wuji_seed):
    with pytest.MonkeyPatch.context() as patch:
        history = _real(wuji_seed, tmp_path_factory.mktemp("configured"), patch)
        _initialize(history)
        _, repo, _ = history
        # The sandbox reports zero available bytes. test_setup covers the default floor.
        config = repo / ".git/wuji/config.json"
        config.write_text(json.dumps({**json.loads(config.read_text()), "floor_bytes": 0}))
    return wuji_seed[0], repo


@pytest.fixture(params=HISTORIES)
def configured(request, tmp_path, monkeypatch):
    return _history(request, tmp_path, monkeypatch, configure=True)


@pytest.fixture(scope="session")
def approved_seed(tmp_path_factory, configured_seed):
    with pytest.MonkeyPatch.context() as patch:
        history = _real(configured_seed, tmp_path_factory.mktemp("approved"), patch)
        tips = land_approved(history)
        w, repo, _ = history
        # Linked worktrees have absolute Git paths. Retire the joined request
        # before copying the integration history to each publication scenario.
        w.remove(repo, repo.parent / "r1")
    return (configured_seed[0], repo), tips


@pytest.fixture(params=HISTORIES)
def approved(request, tmp_path, monkeypatch):
    if request.param == "ccwuji":
        seed, tips = request.getfixturevalue("approved_seed")
        return _real(seed, tmp_path, monkeypatch), tips
    history = _history(request, tmp_path, monkeypatch, configure=True)
    return history, land_approved(history)


@pytest.fixture(scope="session")
def request_seed(tmp_path_factory, configured_seed):
    executable("/usr/sbin/lsof")
    base = tmp_path_factory.mktemp("locked")
    with pytest.MonkeyPatch.context() as patch:
        w, repo, write = _real(configured_seed, base, patch)
        folder = base / "request"
        w.request_folder(repo, "a", "r", folder, ("a",))
        write(folder, "a/file", "edited")
    # Move both ends before repairing private copies so Git cannot find
    # a live worktree at either of the original absolute paths.
    template = tmp_path_factory.mktemp("request-seed")
    repo.rename(template / "repo")
    folder.rename(template / "request")
    return configured_seed[0], template / "repo"


@pytest.fixture
def stale_request(tmp_path, monkeypatch, request_seed):
    w, repo, _ = _real(request_seed, tmp_path, monkeypatch)
    folder = shutil.copytree(request_seed[1].parent / "request", tmp_path / "request")
    git(repo, "worktree", "repair", str(folder))
    lock = Path(git(folder, "rev-parse", "--absolute-git-dir")) / "index.lock"
    assert lock.is_relative_to(repo)
    lock.touch()
    return w, folder, lock


@pytest.fixture
def advance_origin(approved):
    (w, repo, _), _ = approved
    if isinstance(w, FakeWuji):
        return w.advance_origin

    def advance():
        other = git(repo, "commit-tree", "main^{tree}", "-p", "main", "-m", "concurrent change")
        git(repo, "update-ref", "refs/heads/main", other)
    return advance


@pytest.fixture
def broken_wuji(tmp_path):
    return installed_wuji(str(tmp_path / "absent")), installed_wuji(executable("echo"))


@pytest.fixture
def hold_zone(configured):
    w, repo, _ = configured
    locks = []

    def hold(zone):
        name = "join-" + zone
        if isinstance(w, FakeWuji):
            w.held.add(name)
        else:
            lock = repo / ".git" / "wuji" / "locks" / f"{name}.lock"
            lock.parent.mkdir(parents=True, exist_ok=True)
            lock.write_text(f"pid={os.getpid()}\nhost={socket.gethostname()}\nkey=test\nsince={int(time.time())}\n")
            locks.append(lock)

    yield hold
    for lock in locks:
        lock.unlink(missing_ok=True)


@pytest.fixture
def break_zone_folder(configured):
    w, _, _ = configured

    def break_folder(folder):
        if isinstance(w, FakeWuji):
            w.folders[folder].broken = True
        else:
            (Path(git(folder, "rev-parse", "--absolute-git-dir")) / "index").write_bytes(b"junk")

    return break_folder


@pytest.fixture
def hold_land(configured):
    w, repo, _ = configured
    if isinstance(w, FakeWuji):
        w.held.add("land")
        yield w.held.clear
        return
    lock = repo / ".git/wuji/locks/land.lock"
    lock.parent.mkdir(exist_ok=True)
    lock.write_text(f"pid={os.getpid()}\nhost={socket.gethostname()}\nkey=test\nsince={int(time.time())}\n")
    yield lock.unlink
    lock.unlink(missing_ok=True)


@pytest.fixture
def busy_folder(tmp_path):
    from dan.fakes.proc import FakeProc
    from dan.model.process import Result

    clock = FakeClock()
    proc = FakeProc(clock)
    holder = "folders.lock is held by pid 12; nothing ran"

    def attempt(call):
        if clock.monotonic() < 10:
            answer = {"ok": False, "verb": "folder widen", "lines": [holder], "outcome": "busy"}
            return 0, Result(4, json.dumps(answer).encode())
        return 0, Result(0, b'{"ok":true}')

    proc.programs["wuji"] = attempt
    return Wuji(proc, FakeFiles(tmp_path, clock=clock), clock, binary="wuji", env={}), tmp_path, holder
