# codechi:test zit
from types import SimpleNamespace
from io import StringIO

import pytest
from dan.model.process import Result


@pytest.mark.parametrize("manifest,remote,remote_rc,push_rc,branches,calls,warnings", [
    *[pytest.param(manifest, "/mirror", 0, 0, ("lane/cli", "integration", "main"), [
        ("remote", "get-url", "origin"),
        ("push", "-q", "--force", "/mirror", "refs/heads/lane/cli:refs/backup/lane/cli"),
        ("push", "-q", "--force", "/mirror", "refs/heads/integration:refs/backup/integration"),
    ], [], id=name) for name, manifest in [
        ("v55", {"land": {"v55": True}}), ("absent", {}), ("missing", {"land": {}}),
        ("false", {"land": {"v55": False}}), ("string", {"land": {"v55": "true"}}),
    ]],
    ({}, "none", 0, 0, ("lane/cli",), [], []),
    ({}, "mirror", 1, 0, ("lane/cli",), [("remote", "get-url", "origin"), ("remote", "get-url", "mirror")],
        ["Mirror refused: 'mirror' is not a configured remote; give an absolute path or a URL."]),
    ({}, "mirror", 0, 0, ("lane/cli",), [("remote", "get-url", "origin"), ("remote", "get-url", "mirror"),
        ("push", "-q", "--force", "mirror", "refs/heads/lane/cli:refs/backup/lane/cli")], []),
    ({}, None, 0, 1, ("lane/cli", "integration"), [
        ("remote", "get-url", "origin"), ("remote", "get-url", "origin"),
        ("ls-remote", "omega:/Volumes/ColdStorage/backups/team-backup.git"),
    ], ["Backup mirror omega:/Volumes/ColdStorage/backups/team-backup.git is unreachable; nothing pushed."]),
    ({}, "origin", 0, 0, ("lane/cli",), [("remote", "get-url", "origin")],
        ["Backup refused: mirror_remote names origin."]),
    ({}, "/mirror", 0, 1, ("lane/cli",), [("remote", "get-url", "origin"),
        ("push", "-q", "--force", "/mirror", "refs/heads/lane/cli:refs/backup/lane/cli")],
        ["backup push of lane/cli failed: boom"]),
    pytest.param({}, "https://user:tok@host/o/r.git", 0, 1, ("lane/cli",), [
        ("remote", "get-url", "origin"), ("ls-remote", "https://user:tok@host/o/r.git"),
    ], ["Backup mirror https://host/o/r.git is unreachable; nothing pushed."], id="unreachable-credentials"),
    pytest.param({}, "/mirror/credentials", 0, 1, ("lane/cli",), [
        ("remote", "get-url", "origin"),
        ("push", "-q", "--force", "/mirror/credentials", "refs/heads/lane/cli:refs/backup/lane/cli"),
    ], None, id="push-failure-credentials"),
    pytest.param({}, "/mirror/straddle", 0, 1, ("lane/cli",), [
        ("remote", "get-url", "origin"),
        ("push", "-q", "--force", "/mirror/straddle", "refs/heads/lane/cli:refs/backup/lane/cli"),
    ], None, id="push-failure-credentials-straddle"),
], ids=[None, None, None, None, None, "off", "missing-remote", "named-remote", "unreachable", "refused", "failed-push", None, None, None])
def test_v1_backup(runtime_session, manifest, remote, remote_rc, push_rc, branches, calls, warnings):
    seen, output = [], StringIO()

    def git(request):
        args = tuple(request.argv[3:])
        seen.append(args)
        if args == ("remote", "get-url", "origin"):
            return 0, Result(0, b"/public/team.git")
        stderr = b"boom"
        if remote in ("/mirror/credentials", "/mirror/straddle"):
            stderr = b"fatal: unable to access 'https://user:s3cr3t@host/o/r.git/': denied"
            if remote == "/mirror/straddle":
                stderr = b"https://user:s3cr3t@host/o/r.git" + b"x" * 178
        return 0, Result(remote_rc if args[:2] == ("remote", "get-url") else push_rc, stderr=stderr)

    runtime_session.ports.proc.programs["git"] = git
    runtime_session.ports.proc.programs["hostname"] = lambda request: (0, Result(0, b"alpha\n"))
    runtime_session.ports.stdout = lambda: output
    runtime_session.backup(SimpleNamespace(repo="test-repo", base="main", mirror_remote=remote, m=manifest), *branches)
    assert seen == calls
    if warnings is None:
        assert "s3cr3t" not in output.getvalue()
        assert "user:" not in output.getvalue()
        assert "https://host/o/r.git" in output.getvalue()
    else:
        assert output.getvalue().splitlines() == ["  WARN: " + warning for warning in warnings]
