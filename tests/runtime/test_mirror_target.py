# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.model.process import Result
from dan.runtime.mirror_target import mirror_target

ORIGIN = [["git", "-C", "/repo", "remote", "get-url", "origin"]]


@pytest.mark.parametrize("fields,rc,expected,calls,token", [
    ({}, 0, "origin", ORIGIN, ""),
    ({"heads_remote": None}, 0, "origin", ORIGIN, ""),
    ({"heads_remote": "none"}, 0, "", [], ""),
    ({"heads_remote": ""}, 0, "origin", ORIGIN, ""),
    ({"heads_remote": " none "}, 0, "", [], ""),
    ({"heads_remote": "origin"}, 0, "origin", ORIGIN, ""),
    ({"heads_remote": "  origin  "}, 0, "origin", ORIGIN, ""),
    ({"heads_remote": "mirror"}, 0, "mirror", [["git", "-C", "/repo", "remote", "get-url", "mirror"]], ""),
    ({"heads_remote": "missing"}, 1, "", [["git", "-C", "/repo", "remote", "get-url", "missing"]], "missing"),
    ({"heads_remote": "heads/x.git"}, 0, "", [], "heads/x.git"),
    ({"heads_remote": "git@host:team/x.git"}, 0, "git@host:team/x.git", [], ""),
    ({"heads_remote": "https://host/team/x.git"}, 0, "https://host/team/x.git", [], ""),
    ({"heads_remote": "/srv/heads.git"}, 0, "", [], ""),
    ({"heads_remote": "file:///srv/heads.git"}, 0, "", [], ""),
    ({"heads_remote": "~/heads.git"}, 0, "", [], ""),
    ({"heads_remote": "./x:y"}, 0, "", [], ""),
    ({"heads_remote": "  /srv/heads.git  "}, 0, "", [], ""),
    ({"heads_remote": "../heads.git"}, 0, "", [], ""),
    ({"mirror_remote": "/srv/mirror.git"}, 0, "origin", ORIGIN, ""),
    ({"mirror_remote": ""}, 0, "origin", ORIGIN, ""),
    ({"local_only": True, "heads_remote": "mirror"}, 0, "", [], ""),
], ids=["unset", "none", "off", "blank", "padded-off", "origin", "padded-origin", "name", "missing", "relative", "url", "https", "path",
        "file-url", "home-path", "dot-path-colon", "padded-path", "parent-path", "mirror-ignored", "mirror-off-ignored", "local-only"])
def test_mirror_target(runtime_session, capsys, fields, rc, expected, calls, token):
    seen = []

    def git(request):
        seen.append(list(request.argv))
        return 0, Result(rc)

    runtime_session.ports.proc.programs["git"] = git
    assert mirror_target(runtime_session.ports, SimpleNamespace(repo="/repo", **fields)) == expected
    assert seen == calls
    stderr = capsys.readouterr().err
    if token:
        assert len(stderr.splitlines()) == 1
        assert token in stderr
    else:
        assert stderr == ""
