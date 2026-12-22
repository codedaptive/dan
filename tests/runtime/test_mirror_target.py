# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.model.process import Result
from dan.runtime.mirror_target import mirror_target


@pytest.mark.parametrize("remote,rc,expected,calls", [
    (None, 0, "origin", [["git", "-C", "/repo", "remote", "get-url", "origin"]]),
    ("", 0, "", []),
    ("origin", 0, "origin", [["git", "-C", "/repo", "remote", "get-url", "origin"]]),
    ("mirror", 0, "mirror", [["git", "-C", "/repo", "remote", "get-url", "mirror"]]),
    ("missing", 1, "", [["git", "-C", "/repo", "remote", "get-url", "missing"]]),
    ("git@host:team/x.git", 0, "git@host:team/x.git", []),
    ("/srv/mirror.git", 0, "/srv/mirror.git", []),
], ids=["default", "off", "origin", "mirror", "missing", "url", "path"])
def test_mirror_target(runtime_session, remote, rc, expected, calls):
    seen = []

    def git(request):
        seen.append(list(request.argv))
        return 0, Result(rc)

    runtime_session.ports.proc.programs["git"] = git
    assert mirror_target(runtime_session.ports, SimpleNamespace(repo="/repo", mirror_remote=remote)) == expected
    assert seen == calls
