# codechi:test zit
from pathlib import Path

import pytest

from dan.testing.landing_folders import publish_heads_case, remote_refs


@pytest.mark.parametrize("case", [
    pytest.param("behind", id="behind"),
    pytest.param("current", id="already-current"),
    pytest.param("unset", id="unset"),
    pytest.param("none", id="none"),
    pytest.param("origin", id="origin"),
    pytest.param("origin-verified", id="origin-verified"),
    pytest.param("origin-behind", id="origin-behind"),
    pytest.param("unknown-name", id="unknown-name"),
    pytest.param("local", id="local-path"),
    pytest.param("diverged", id="diverged"),
    pytest.param("unreachable", id="unreachable"),
    pytest.param("readback", id="readback-mismatch"),
])
def test_push_heads(tmp_path, monkeypatch, capsys, case):
    from dan.landing.publication.push_heads import push_heads

    c = publish_heads_case(tmp_path, monkeypatch, Path(__file__).resolve().parents[3] / "bin")
    found = c.old
    if case == "current":
        c.git(c.repo, "push", "github", f"{c.commit}:refs/heads/main")
        c.git(c.repo, "remote", "set-url", "--push", "github", tmp_path / "missing.git")
    elif case in ("unset", "none", "origin", "local"):
        c.team.heads_remote = {"unset": None, "none": "none", "origin": "origin", "local": str(c.remote)}[case]
    elif case in ("origin-verified", "origin-behind"):
        c.team.heads_remote = "origin"
        if case == "origin-verified":
            c.git(c.repo, "push", "origin", f"{c.commit}:refs/heads/main")
    elif case == "unknown-name":
        c.team.heads_remote = "nosuch"
    elif case == "diverged":
        found = c.git(c.repo, "commit-tree", f"{c.old}^{{tree}}", "-p", c.old, "-m", "other")
        c.git(c.repo, "push", "github", f"{found}:refs/heads/main")
    elif case == "unreachable":
        c.git(c.repo, "remote", "set-url", "github", tmp_path / "missing.git")
    elif case == "readback":
        hook = c.remote / "hooks" / "post-receive"
        hook.write_text(f"#!/bin/sh\ngit update-ref refs/heads/main {c.old}\n")
        hook.chmod(0o755)

    options = {"verify_origin": True} if case in ("origin-verified", "origin-behind") else {}
    if case in ("diverged", "unreachable", "readback", "origin-behind", "unknown-name"):
        with pytest.raises(SystemExit) as exc:
            push_heads(c.ports, c.team, "main", c.commit, **options)
        assert exc.value.code == 1
        err = capsys.readouterr().err
        if case != "unknown-name":
            assert len(err.splitlines()) == 1
        line = err.splitlines()[-1]
        remote = {"origin-behind": "origin", "unknown-name": "nosuch"}.get(case, "github")
        assert all(word in line for word in (remote, "main", c.commit, "kept"))
        if case == "unreachable":
            assert "read back none" in err
        elif case != "unknown-name":
            assert found in line
    else:
        assert push_heads(c.ports, c.team, "main", c.commit, **options) is None
        assert capsys.readouterr().err == ""
    assert remote_refs(c) == {"refs/heads/main": c.commit if case in ("behind", "current") else found}
    assert c.git(tmp_path / "origin.git", "rev-parse", "refs/heads/main") == (
        c.commit if case == "origin-verified" else c.old
    )
