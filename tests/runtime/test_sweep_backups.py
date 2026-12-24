# codechi:test zut
from types import SimpleNamespace
from io import StringIO

import pytest
from dan.model.process import Result


@pytest.mark.parametrize("manifest,remote,rc,expected,calls,warnings", [
    ({"land": {"v55": True}}, "none", 0, {}, [], []),
    ({"land": {"v55": True}}, "mirror", 0, {"worktree-a": "a", "wo/cli/b": "b"}, [
        ("remote", "get-url", "origin"), ("remote", "get-url", "mirror"), ("ls-remote", "mirror", "refs/backup/*"),
    ], []),
    ({"land": {"v55": False}}, "mirror", 0, {"worktree-a": "a", "wo/cli/b": "b"}, [
        ("remote", "get-url", "origin"), ("remote", "get-url", "mirror"), ("ls-remote", "mirror", "refs/backup/*"),
    ], []),
    ({"land": {"v55": True}}, "mirror", 1, {}, [
        ("remote", "get-url", "origin"), ("remote", "get-url", "mirror"), ("ls-remote", "mirror", "refs/backup/*"),
    ], ["backup mirror not read (fatal: unavailable); none deleted there"]),
], ids=["off", "named", "v54-named", "read-failure"])
def test_sweep_backups(runtime_session, manifest, remote, rc, expected, calls, warnings):
    seen, output = [], StringIO()

    def git(request):
        args = tuple(request.argv[3:])
        seen.append(args)
        if args[0] == "remote":
            return 0, Result(0, args[-1].encode())
        return 0, Result(rc if args[0] == "ls-remote" else 0,
                         b"a refs/backup/worktree-a\nb refs/backup/wo/cli/b\n",
                         b"fatal: unavailable")

    runtime_session.ports.proc.programs["git"] = git
    runtime_session.ports.stdout = lambda: output
    team = SimpleNamespace(repo="/repo", mirror_remote=remote, m=manifest)
    assert runtime_session.sweep_backups(team, "/repo") == expected
    assert seen == calls
    assert output.getvalue().splitlines() == ["  WARN: " + warning for warning in warnings]
