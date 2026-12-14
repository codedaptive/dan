"""Wire the Git contract to an isolated Git installation and the in-memory repository."""
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.git import FakeGit


@pytest.fixture(params=["adapter", "fake"])
def empty_repository(request, tmp_path):
    case = SimpleNamespace()
    case.repo = str(tmp_path / "repo")
    case.other = str(tmp_path / "linked checkout")
    if request.param == "fake":
        case.git = FakeGit(FakeClock(1_700_000_000))
        case.git.init(case.repo)
        case.write = lambda name, data, repo=case.repo: case.git.working(repo).files.update({name: data})
        case.sparse = lambda: setattr(case.git.working(case.repo), "sparse", ("dir",))
    else:
        if not shutil.which("git"):
            pytest.skip("git unavailable")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path), GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file")
        proc = ProcAdapter()
        init = proc.run(["git", "init", "-q", "-b", "main", case.repo], cwd=str(tmp_path), env=env)
        assert init.returncode == 0, init.stderr
        case.git = GitAdapter(proc, LocalFiles(), env=env)

        def write(name, data, repo=case.repo):
            path = Path(repo, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        def sparse():
            result = proc.run(["git", "sparse-checkout", "set", "dir"], cwd=case.repo, env=env)
            assert not result.returncode, result.stderr

        case.write, case.sparse = write, sparse
    case.git.set_config(case.repo, "user.name", "Dan")
    case.git.set_config(case.repo, "user.email", "dan@example.invalid")
    return case


@pytest.fixture
def repository(empty_repository):
    case = empty_repository
    case.write("dir/file", b"first\n")
    case.write("bytes", b"\x00\xff")
    case.git.stage(case.repo)
    case.base = case.git.commit(case.repo, "root")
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
