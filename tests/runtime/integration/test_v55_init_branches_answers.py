# codechi:test zit
import sys
import tomllib
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case,candidate,main,remote", [
    ("record", "cand", "prod", "mirror-remote"),
    ("no-record", "candidate", "main", None),
    ("manifest", "keep-c", "keep-m", "keep"),
    ("running", "cand", "prod", "mirror-remote"),
    ("base-missing", "cand", "prod", "mirror-remote"),
    ("partial-branches", "keep-c", "prod", "mirror-remote"),
])
def test_branch_step(case, candidate, main, remote, init_git_team, capsys):
    from dan.runtime.init.branch_step import branch_step

    home, git, make = init_git_team
    if case != "no-record":
        record = home / ".codeteam" / "install.toml"
        record.parent.mkdir()
        record.write_text('[branches]\ncandidate = "cand"\nmain = "prod"\n'
                          '[mirror]\nremote = "mirror-remote"\n')
    extra = 'mirror_remote = "keep"\n' if case == "manifest" else ""
    session, t = make(branch="work" if case == "base-missing" else "develop", extra=extra)
    if case in ("manifest", "partial-branches"):
        with t.manifest.open("a") as file:
            file.write('\n[branches]\ncandidate = "keep-c"\n')
            if case == "manifest":
                file.write('main = "keep-m"\n')
        t = session.Team(t.manifest)
    before = t.manifest.read_bytes()
    original = tomllib.loads(before.decode())
    head = git("rev-parse", "HEAD")
    refs = git("for-each-ref", "--format=%(refname)", "refs/heads")
    branch_step(session, t, {"product": "p", "lanes": {}}, case != "running")
    output = capsys.readouterr().out
    if case == "running":
        assert t.manifest.read_bytes() == before
        assert git("for-each-ref", "--format=%(refname)", "refs/heads") == refs
        assert output == ""
        return
    updated = t.manifest.read_bytes().decode()
    if case == "manifest":
        assert updated.encode() == before
        assert not any(line.startswith(("  candidate = ", "  main = ", "  mirror_remote = "))
                       for line in output.splitlines())
    else:
        taken = {"main": main}
        if remote is not None:
            taken["mirror_remote"] = remote
        if case != "partial-branches":
            taken["candidate"] = candidate
        else:
            assert not any(line.startswith("  candidate = ") for line in output.splitlines())
            assert updated.splitlines().count("[branches]") == 1
        for key, value in taken.items():
            assert f"  {key} = {value}" in output.splitlines()
            inserted = f'{key} = "{value}"\n'
            assert inserted in updated
            updated = updated.replace(inserted, "", 1)
        if case != "partial-branches":
            assert "\n[branches]\n" in updated
            updated = updated.replace("\n[branches]\n", "", 1)
        assert updated.encode() == before
    if case == "no-record":
        assert any("ccdan install" in line and "not" in line.lower() for line in output.splitlines())
        assert "  mirror_remote = private mirror" in output.splitlines()
    parsed = tomllib.loads(t.manifest.read_text())
    assert parsed["branches"] == {"candidate": candidate, "main": main}
    assert parsed.get("mirror_remote") == remote
    for key, value in original.items():
        if case != "partial-branches" or key != "branches":
            assert parsed[key] == value
    assert t.m["branches"] == {"candidate": candidate, "main": main}
    assert t.m.get("mirror_remote") == remote
    for name in {"develop", candidate, main}:
        assert git("rev-parse", "--verify", f"refs/heads/{name}") == head
    assert any("unguarded" in line.lower() and candidate in line and main in line
               for line in output.splitlines())


def test_cmd_init_dry_run(init_git_team, capsys):
    from dan.runtime.init.create import cmd_init

    home, git, make = init_git_team
    record = home / ".codeteam" / "install.toml"
    record.parent.mkdir()
    record.write_text('[branches]\ncandidate = "cand"\nmain = "prod"\n'
                      '[mirror]\nremote = "mirror-remote"\n')
    session, t = make()
    (t.repo / "runtime").mkdir()
    (t.repo / "runtime" / "tracked.txt").write_text("tracked\n")
    git("add", "runtime/tracked.txt")
    git("commit", "-q", "-m", "add runtime lane")
    before = t.manifest.read_bytes()
    refs = git("for-each-ref", "--format=%(refname)", "refs/heads")
    assert not t.sessions_file.exists()
    cmd_init(session, t, SimpleNamespace(all_lanes=False, lanes="runtime", dry_run=True,
                                         manifest=str(t.manifest)))
    output = capsys.readouterr().out.splitlines()
    assert t.manifest.read_bytes() == before
    assert git("for-each-ref", "--format=%(refname)", "refs/heads") == refs
    assert "  dry run: nothing changed" in output
    assert not any(line.startswith(("  candidate = ", "  main = ", "  mirror_remote = ")) for line in output)


@pytest.mark.parametrize("case", ["on-base", "base-missing", "running-base-missing", "other-branch"])
def test_discovery_ref(case, init_git_team):
    from dan.runtime.init.discovery_ref import discovery_ref

    _, git, make = init_git_team
    session, t = make(branch="develop" if case == "on-base" else "work")
    if case == "other-branch":
        git("branch", "develop")
    v55 = session.v55_provision(t)
    if case in ("other-branch", "running-base-missing"):
        with pytest.raises(SystemExit, match="must be the checkout"):
            discovery_ref(session, t, v55, case != "running-base-missing")
    else:
        assert discovery_ref(session, t, v55, True) == ("develop" if case == "on-base" else "HEAD")


def test_branch_step_terminal(init_git_team, monkeypatch, capsys):
    from dan.runtime.init.branch_step import branch_step

    class TerminalInput:
        def __init__(self):
            self.lines = iter(("c2\n", "\n", "-\n"))

        def isatty(self):
            return True

        def readline(self):
            return next(self.lines, "")

    home, _, make = init_git_team
    record = home / ".codeteam" / "install.toml"
    record.parent.mkdir()
    record.write_text('[branches]\ncandidate = "cand"\nmain = "prod"\n'
                      '[mirror]\nremote = "mirror-remote"\n')
    session, t = make()
    monkeypatch.setattr(sys, "stdin", TerminalInput())
    branch_step(session, t, {"product": "p", "lanes": {}}, True)
    parsed = tomllib.loads(t.manifest.read_text())
    assert parsed["branches"] == {"candidate": "c2", "main": "prod"}
    assert parsed["mirror_remote"] == "none"
