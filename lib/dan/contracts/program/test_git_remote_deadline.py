from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.fixture(params=["adapter", "fake"])
def slow_git(request):
    clock = FakeClock()
    if request.param == "adapter":
        proc = FakeProc(clock)
        proc.programs["git"] = lambda call: (10.0, Result(
            0, b"0123456789012345678901234567890123456789\trefs/heads/main\n"
               b"abcdefabcdefabcdefabcdefabcdefabcdefabcd\trefs/heads/topic\n",
        ))
        git = GitAdapter(proc, LocalFiles(), env={})
        expected = {"refs/heads/main": "0123456789012345678901234567890123456789",
                    "refs/heads/topic": "abcdefabcdefabcdefabcdefabcdefabcdefabcd"}
        fetch_effect = lambda: [(p.invocation.cwd, p.invocation.argv) for p in proc.processes.values()]
        expected_fetch = [("/repo", ("git", "fetch", "origin",
                                     "+refs/heads/topic:refs/remotes/origin/topic"))]
    else:
        git = FakeGit(clock)
        git.init("/repo")
        remote = git.init("/remote")
        git.set_config("/repo", "remote.origin.url", "/remote")
        git.commit("/repo", "initial", allow_empty=True)
        topic = git.commit("/remote", "topic", allow_empty=True)
        del remote.refs["refs/heads/main"]
        remote.refs.update({"refs/heads/topic": topic,
                            "refs/heads/other": "abcdefabcdefabcdefabcdefabcdefabcdefabcd"})
        expected = {"refs/heads/topic": topic,
                    "refs/heads/other": "abcdefabcdefabcdefabcdefabcdefabcdefabcd"}
        git.remote_seconds = 10.0
        fetch_effect = lambda: git.resolve("/repo", "refs/remotes/origin/topic")
        expected_fetch = topic
    return SimpleNamespace(git=git, clock=clock, expected=expected,
                           fetch_effect=fetch_effect, expected_fetch=expected_fetch)
