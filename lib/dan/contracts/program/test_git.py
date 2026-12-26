# codechi:test zit
"""Wire the Git contract to an isolated Git installation and the in-memory repository."""
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.contracts.program.repo import checkout
from dan.fakes.clock import FakeClock
from dan.fakes.git import FakeGit



def _adapter(tmp_path, seed, patch):
    repo = checkout(seed, tmp_path, patch)
    env = dict(os.environ)
    proc = ProcAdapter()

    def write(name, data, repo=repo):
        path = Path(repo, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def sparse():
        result = proc.run(["git", "sparse-checkout", "set", "dir"], cwd=str(repo), env=env)
        assert not result.returncode, result.stderr

    return SimpleNamespace(repo=str(repo), other=str(tmp_path / "linked checkout"),
                           git=GitAdapter(proc, LocalFiles(), env=env), write=write, sparse=sparse)


def _fake(tmp_path):
    case = SimpleNamespace(repo=str(tmp_path / "repo"), other=str(tmp_path / "linked checkout"),
                           git=FakeGit(FakeClock(1_700_000_000)))
    case.git.init(case.repo)
    case.write = lambda name, data, repo=case.repo: case.git.working(repo).files.update({name: data})
    case.sparse = lambda: setattr(case.git.working(case.repo), "sparse", ("dir",))
    case.git.set_config(case.repo, "user.name", "Dan")
    case.git.set_config(case.repo, "user.email", "dan@example.invalid")
    return case


def _populate(case):
    case.write("dir/file", b"first\n")
    case.write("bytes", b"\x00\xff")
    case.git.stage(case.repo)
    case.base = case.git.commit(case.repo, "root")
    return case


@pytest.fixture(scope="session")
def committed_seed(tmp_path_factory, git_seed):
    with pytest.MonkeyPatch.context() as patch:
        case = _populate(_adapter(tmp_path_factory.mktemp("committed"), git_seed, patch))
    return case.repo, case.base


@pytest.fixture(params=["adapter", "fake"])
def empty_repository(request, tmp_path, monkeypatch):
    if request.param == "fake":
        return _fake(tmp_path)
    return _adapter(tmp_path, request.getfixturevalue("git_seed"), monkeypatch)


@pytest.fixture(params=["adapter", "fake"])
def repository(request, tmp_path, monkeypatch):
    if request.param == "fake":
        return _populate(_fake(tmp_path))
    seed, base = request.getfixturevalue("committed_seed")
    case = _adapter(tmp_path, seed, monkeypatch)
    case.base = base
    return case


@pytest.fixture
def history_calls(repository, monkeypatch):
    """Observe the adapter's actual processes without replacing Git's answers."""
    if isinstance(repository.git, FakeGit):
        return None
    calls = []
    run = repository.git.proc.run

    def record(argv, **kwargs):
        calls.append((kwargs["cwd"], argv))
        return run(argv, **kwargs)

    monkeypatch.setattr(repository.git.proc, "run", record)
    return calls


@pytest.mark.parametrize("repository", ["adapter"], indirect=True)
def test_guarded_git_environment(repository, tmp_path, monkeypatch):
    env = dict(repository.git.env, GIT_GLOB_PATHSPECS="1", GIT_DIR=str(tmp_path / "bogus"))
    env.pop("GIT_LITERAL_PATHSPECS", None)
    proc = repository.git.proc
    run = proc.run
    calls = []

    def record(argv, **kwargs):
        calls.append((argv, kwargs["env"]))
        return run(argv, **kwargs)

    monkeypatch.setattr(proc, "run", record)
    git = GitAdapter(proc, LocalFiles(), env=env, guarded=True)
    assert git.inside_worktree(repository.repo)
    (argv, actual_env), = calls
    assert actual_env["GIT_LITERAL_PATHSPECS"] == "1"
    assert actual_env["GIT_CEILING_DIRECTORIES"] == str(tmp_path.absolute())
    assert "GIT_GLOB_PATHSPECS" not in actual_env
    assert "GIT_DIR" not in actual_env
    assert "--no-optional-locks" in argv
