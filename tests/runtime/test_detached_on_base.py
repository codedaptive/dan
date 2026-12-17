# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.init.plan import detached_on_base


@pytest.mark.parametrize("branch,head,is_ancestor,expected", [
    pytest.param("", "base", True, True, id="detached-at-base"),
    pytest.param("", "ancestor", True, True, id="detached-at-ancestor"),
    pytest.param("", "other", False, False, id="detached-off-base"),
    pytest.param("other-branch", "base", True, False, id="other-branch-at-base"),
])
def test_detached_on_base(shared_files, branch, head, is_ancestor, expected):
    repo = Path("/fixture/repo")
    team = SimpleNamespace(repo=repo, base="main")
    commits = {"HEAD": head, "refs/heads/main": "base"}

    def git(job):
        assert job.argv[:3] == ("git", "-C", str(repo))
        args = job.argv[3:]
        if args == ("symbolic-ref", "-q", "--short", "HEAD"):
            return 0, Result(int(not branch), branch.encode())
        if args[0] == "rev-parse":
            refs = [arg.removesuffix("^{commit}") for arg in args[1:] if not arg.startswith("-")]
            assert len(refs) == 1 and refs[0] in commits
            return 0, Result(0, (commits[refs[0]] + "\n").encode())
        assert args == ("merge-base", "--is-ancestor", head, "base")
        return 0, Result(int(not is_ancestor))

    proc = FakeProc(shared_files.clock)
    proc.programs["git"] = git
    assert detached_on_base(SimpleNamespace(proc=proc, files=shared_files, env={}), team) is expected
