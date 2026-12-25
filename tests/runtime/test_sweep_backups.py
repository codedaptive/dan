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
    pytest.param({"land": {"v55": True}}, "https://user:s3cr3t@host/o/r.git", 1, {}, [
        ("remote", "get-url", "origin"),
        ("ls-remote", "https://user:s3cr3t@host/o/r.git", "refs/backup/*"),
    ], ["backup mirror not read (fatal: unable to access 'https://host/o/r.git/': denied); none deleted there"],
        id="read-failure-credentials"),
], ids=["off", "named", "v54-named", "read-failure", None])
def test_sweep_backups(runtime_session, manifest, remote, rc, expected, calls, warnings):
    seen, output = [], StringIO()

    def git(request):
        args = tuple(request.argv[3:])
        seen.append(args)
        if args[0] == "remote":
            return 0, Result(0, args[-1].encode())
        return 0, Result(rc if args[0] == "ls-remote" else 0,
                         b"a refs/backup/worktree-a\nb refs/backup/wo/cli/b\n",
                         (b"fatal: unable to access 'https://user:s3cr3t@host/o/r.git/': denied"
                          if remote.startswith("https://") else b"fatal: unavailable"))

    runtime_session.ports.proc.programs["git"] = git
    runtime_session.ports.stdout = lambda: output
    team = SimpleNamespace(repo="/repo", mirror_remote=remote, m=manifest)
    assert runtime_session.sweep_backups(team, "/repo") == expected
    assert seen == calls
    assert "s3cr3t" not in output.getvalue()
    if remote.startswith("https://"):
        assert "https://host/o/r.git" in output.getvalue()
    assert output.getvalue().splitlines() == ["  WARN: " + warning for warning in warnings]
