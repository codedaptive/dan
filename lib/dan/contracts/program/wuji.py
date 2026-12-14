"""Wire real and in-memory Wuji into the same scenarios."""
import json
import os
import socket
import time
from pathlib import Path

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.adapters.wuji import Wuji
from dan.contracts.program.repo import commit, executable, git, repository
from dan.fakes.clock import FakeClock
from dan.fakes.wuji import FakeWuji


def _wuji(binary):
    return Wuji(ProcAdapter(), LocalFiles(), SystemClock(), binary=binary, env=os.environ)


def _real(tmp_path, monkeypatch):
    installed = Path.home() / ".local/bin/ccwuji"
    binary = executable(str(installed) if installed.is_file() else "ccwuji")
    repo = repository(tmp_path, monkeypatch)
    for zone in ("a", "b"):
        (repo / zone).mkdir()
        (repo / zone / "file").write_text("base")
    commit(repo)
    for name in ("zone/a", "zone/b", "integration"):
        git(repo, "branch", name)
    return _wuji(binary), repo, lambda folder, path, text: (folder / path).write_text(text)


@pytest.fixture(params=["ccwuji", "memory"])
def history(request, tmp_path, monkeypatch):
    if request.param == "memory":
        w = FakeWuji(FakeClock(), {"a/file": "base", "b/file": "base"})
        return w, tmp_path / "repo", w.write
    return _real(tmp_path, monkeypatch)


def _configure(history):
    w, repo, _ = history
    w.initialize(repo, "main", "integration", {"a": ["a"], "b": ["b"]})
    if isinstance(w, FakeWuji):
        return history
    # Wuji reports 0 available bytes under the sandbox. Only these tiny scratch
    # repositories use a zero floor. Test default init separately.
    config = repo / ".git/wuji/config.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "floor_bytes": 0}))
    return history


@pytest.fixture
def configured(history):
    return _configure(history)


@pytest.fixture
def stale_request(tmp_path, monkeypatch):
    w, repo, write = _configure(_real(tmp_path, monkeypatch))
    executable("/usr/sbin/lsof")
    folder = tmp_path / "request"
    w.request_folder(repo, "a", "r", folder, ("a",))
    write(folder, "a/file", "edited")
    lock = Path(git(folder, "rev-parse", "--absolute-git-dir")) / "index.lock"
    lock.touch()
    return w, folder, lock


@pytest.fixture
def advance_origin(history):
    w, repo, _ = history
    if isinstance(w, FakeWuji):
        return w.advance_origin

    def advance():
        other = git(repo, "commit-tree", "main^{tree}", "-p", "main", "-m", "concurrent change")
        git(repo, "update-ref", "refs/heads/main", other)
    return advance


@pytest.fixture
def broken_wuji(tmp_path):
    return _wuji(str(tmp_path / "absent")), _wuji(executable("echo"))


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
    from dan.fakes.files import FakeFiles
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
