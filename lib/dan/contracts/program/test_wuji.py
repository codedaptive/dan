# codechi:test zit
"""Wire real and in-memory Wuji into the same scenarios."""
import json
import os
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.adapters.wuji import Wuji
from dan.contracts.program.repo import checkout, commit, executable, git
from dan.contracts.test_wuji import _save, land_approved
from dan.failures.parse_fault_line import parse_fault_line
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.fakes.wuji import FakeWuji
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.program.wujiflow import workflow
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
        git(repo, "checkout", "-q", "--detach")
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


class _CheckpointRig:
    ref = "refs/heads/req/a/r"

    def __init__(self, history, checkpoint_remote):
        self.w, self.repo, self._write = history
        self.folder = self.repo.parent / "r"
        self.bare = self.repo.parent / "checkpoint.git"
        self.w.initialize(self.repo, "main", "integration", {"a": ["a"], "b": ["b"]},
                          checkpoint_remote=checkpoint_remote)
        self._setup()
        self.w.request_folder(self.repo, "a", "r", self.folder, ("a",))

    def _setup(self):
        if self.w.git:
            self.w.git.init(str(self.bare))
            self.w.git.set_config(self.repo, "remote.checkpoint.url", str(self.bare))

    def write(self, path: str, text: str) -> None:
        self._write(self.folder, path, text)

    def text(self, path: str) -> str | None:
        f = self.w.folders[self.folder]
        return f.edits.get(path, self.w.trees[f.tip].get(path))

    def local_tip(self) -> str:
        return self.w.folders[self.folder].tip

    def remote_tip(self) -> str | None:
        return self.w.checkpoint.remote_tip(self.ref)

    def refuse_push(self) -> None:
        self.w.checkpoint.refuse_push = True

    def allow_push(self) -> None:
        self.w.checkpoint.refuse_push = False

    def mismatch(self) -> None:
        self.w.checkpoint.mismatch = True

    def unreachable(self) -> None:
        self.w.checkpoint.unreachable = True

    def diverge(self) -> str:
        return self.w.checkpoint.diverge(self.ref)

    def hang(self) -> None:
        self.w.checkpoint.hang = True

    def started(self) -> bool:
        return not self.w.checkpoint.hang

    def rebase(self) -> str:
        other = self.repo.parent / "o"
        self.w.request_folder(self.repo, "a", "o", other, ("a",))
        self._write(other, "a/other", "other")
        self.w.save(other, ("a/other",), "other")
        self.w.join(other)
        self.w.join(self.folder)
        return self.local_tip()


class _BareCheckpointRig(_CheckpointRig):
    def _setup(self):
        config = self.repo / ".git/wuji/config.json"
        config.write_text(json.dumps({**json.loads(config.read_text()), "floor_bytes": 0}))
        git(self.repo.parent, "init", "--bare", str(self.bare))
        git(self.repo, "remote", "add", "checkpoint", str(self.bare))
        for key in ("user.name", "user.email"):
            git(self.bare, "config", key, git(self.repo, "config", key))

    def text(self, path: str) -> str | None:
        file = self.folder / path
        return file.read_text() if file.exists() else None

    def local_tip(self) -> str:
        return git(self.folder, "rev-parse", "HEAD")

    def remote_tip(self) -> str | None:
        result = subprocess.run(["git", "--git-dir", str(self.bare), "rev-parse", "--verify", "-q", self.ref],
                                capture_output=True, text=True)
        if result.returncode == 1:
            return None
        result.check_returncode()
        return result.stdout.strip()

    def _hook(self, name, body):
        hook = self.bare / "hooks" / name
        hook.write_text("#!/bin/sh\nset -e\n" + body + "\n")
        hook.chmod(0o755)

    def refuse_push(self) -> None:
        self._hook("pre-receive", "exit 1")

    def allow_push(self) -> None:
        (self.bare / "hooks/pre-receive").unlink()

    def mismatch(self) -> None:
        self._hook("post-receive", '''read old new ref
moved=$(git commit-tree "$new^{tree}" -p "$new" -m moved)
git update-ref "$ref" "$moved" "$new"
rm "$0"''')

    def unreachable(self) -> None:
        self.bare.rename(self.bare.with_suffix(".away"))

    def diverge(self) -> str:
        tip = self.remote_tip()
        moved = git(self.bare, "commit-tree", f"{tip}^{{tree}}", "-p", tip, "-m", "moved")
        git(self.bare, "update-ref", self.ref, moved, tip)
        return moved

    def hang(self) -> None:
        clock = FakeClock()
        self._proc = FakeProc(clock)
        self._proc.programs[self.w.binary] = lambda invocation: (60, Result(0))
        self.w.proc, self.w.clock = self._proc, clock

    def started(self) -> bool:
        return any(p.invocation.argv[1:2] == ("save-push",) for p in self._proc.processes.values())


@pytest.fixture(params=["standin", *HISTORIES])
def save_push(request, tmp_path, monkeypatch) -> Callable[..., _CheckpointRig]:
    def make(checkpoint_remote="checkpoint"):
        if request.param in ("memory", "linked"):
            return _CheckpointRig(_history(request, tmp_path, monkeypatch), checkpoint_remote)
        binary, template = request.getfixturevalue("wuji_seed")
        if request.param == "ccwuji" and subprocess.run([binary, "help", "save-push"], capture_output=True).returncode:
            pytest.skip("installed ccwuji does not support save-push")
        tool = str(Path(__file__).with_name("ccwuji_save_push_standin.py")) if request.param == "standin" else binary
        history = _real((tool, template), tmp_path, monkeypatch)
        if request.param == "standin":
            history[0].env["SAVE_PUSH_STANDIN_WUJI"] = binary
        return _BareCheckpointRig(history, checkpoint_remote)
    return make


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


@pytest.fixture
def promotable(approved, tmp_path):
    (w, repo, write), (landed, _) = approved
    if isinstance(w, FakeWuji):
        w.protect("stable")
        if w.git:
            remote_tip = lambda: w.git.remote_refs(repo, "origin")["refs/heads/stable"]
        else:
            remote_tip = lambda: w.protected["stable"]
    else:
        remote = tmp_path / "origin.git"
        git(tmp_path, "init", "--bare", "-b", "main", str(remote))
        git(repo, "remote", "add", "origin", str(remote))
        git(repo, "branch", "stable", "main")
        git(repo, "push", "origin", "main", "stable")
        subprocess.run([w.binary, "guard", "install", "--protect", "stable", "--json",
                        "--actor", "codeteam-land"], cwd=repo, check=True, capture_output=True)
        remote_tip = lambda: git(tmp_path, "--git-dir", str(remote), "rev-parse", "stable")
    return (w, repo, write), landed, remote_tip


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
def check_out_base(approved):
    (w, repo, _), _ = approved

    def attach():
        if isinstance(w, FakeWuji):
            if w.git is None:
                w.checked_out = True
                return lambda: w.origin
            w.git.checkout(repo, "main")
            return lambda: w.git.resolve(repo, "refs/heads/main")
        git(repo, "checkout", "-q", "main")
        return lambda: git(repo, "rev-parse", "refs/heads/main")

    return attach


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
def hold_join(configured):
    w, repo, _ = configured
    folder = _save(configured, "r1")
    released = threading.Event()
    timers = []
    if isinstance(w, FakeWuji):
        w.held.add("join-a")

        def release():
            w.held.discard("join-a")
            released.set()
    else:
        config = repo / ".git/wuji/config.json"
        config.write_text(json.dumps({**json.loads(config.read_text()), "join_wait_seconds": 0}))
        lock = repo / ".git/wuji/locks/join-a.lock"
        lock.parent.mkdir(exist_ok=True)
        lock.write_text(f"pid={os.getpid()}\nhost={socket.gethostname()}\nkey=test\nsince={int(time.time())}\n")

        def release():
            lock.unlink(missing_ok=True)
            released.set()

    def release_later():
        if isinstance(w, FakeWuji):
            w.clock.call_later(1, release)
        else:
            timer = threading.Timer(1, release)
            timers.append(timer)
            timer.start()
        return released

    yield folder, release_later
    for timer in timers:
        timer.cancel()
        timer.join()
    release()


def _busy_proc(clock, held):
    proc = FakeProc(clock)
    holder = "folders.lock is held by pid 12; nothing ran"

    def attempt(call):
        if clock.monotonic() < held:
            answer = {"ok": False, "verb": "folder widen", "lines": [holder], "outcome": "busy"}
            return 0, Result(4, json.dumps(answer).encode())
        return 0, Result(0, b'{"ok":true}')

    proc.programs["wuji"] = attempt
    return proc, holder


@pytest.fixture
def busy_folder(tmp_path):
    clock = FakeClock()
    proc, holder = _busy_proc(clock, 10)
    return Wuji(proc, FakeFiles(tmp_path, clock=clock), clock, binary="wuji", env={}), tmp_path, holder


@pytest.fixture
def held_busy_folder(tmp_path):
    def build(held):
        clock = FakeClock()
        proc, holder = _busy_proc(clock, held)
        files = FakeFiles(tmp_path, clock=clock)
        fault_log = tmp_path / "fault.log"
        w = Wuji(proc, files, clock, binary="wuji", env={}, fault_log=fault_log)

        def faults():
            return [parse_fault_line(line) for line in files.read_text(fault_log).splitlines()] if files.exists(fault_log) else []

        return w, tmp_path, clock, holder, faults

    return build


@pytest.mark.parametrize(
    ("held", "count", "elapsed", "bound"),
    [
        pytest.param(1700, 0, None, None, id="under-threshold"),
        pytest.param(1900, 1, None, None, id="over-threshold"),
        pytest.param(3700, 1, None, None, id="long-wait"),
        pytest.param(100000, 1, 100000, None, id="unbounded"),
        pytest.param(50, 0, None, 60, id="bound-under"),
        pytest.param(120, 1, None, 60, id="bound-over"),
    ],
)
def test_lock_wait_fault(held_busy_folder, held, count, elapsed, bound):
    w, folder, clock, _, faults = held_busy_folder(held)
    if bound is not None:
        w = Wuji(w.proc, w.files, clock, binary="wuji", env={}, fault_log=w.fault_log, bound=bound)
    start = clock.monotonic()
    assert w.widen(folder, ("docs",))["ok"] is True
    records = faults()
    assert len(records) == count
    for record in records:
        assert record is not None
        assert (record.reason, record.tool, record.folder) == ("lock-wait", "ccdan", str(folder))
        if bound is not None:
            assert record.minutes_lost == bound / 60
    if elapsed is not None:
        assert clock.monotonic() - start == elapsed


@pytest.mark.parametrize(
    ("manifest", "minutes"),
    [
        pytest.param("[land]\nlock_wait_deadline_s = 60\n", [1.0], id="manifest-bound"),
        pytest.param(None, [], id="no-manifest"),
    ],
)
def test_workflow_lock_wait_bound(held_busy_folder, monkeypatch, manifest, minutes):
    w, folder, clock, _, _ = held_busy_folder(120)
    if manifest is None:
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    else:
        w.files.write_text(folder / "team.toml", manifest)
        monkeypatch.setenv("CODETEAM_MANIFEST", str(folder / "team.toml"))
    flow = workflow(proc=w.proc, files=w.files, clock=clock, binary="wuji")
    assert flow.codeteam_ccwuji(["folder", "widen", str(folder), "docs"], folder)["ok"] is True
    path = fault_log_path(w.files.expanduser("~"))
    records = [parse_fault_line(line) for line in w.files.read_text(path).splitlines()] if w.files.exists(path) else []
    assert len(records) == len(minutes)
    for record, expected in zip(records, minutes):
        assert record is not None
        assert record.minutes_lost == expected
