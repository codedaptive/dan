# codechi:test zit
import json
import os
import shlex

import pytest


@pytest.mark.parametrize("table,kind,entry,operation,allowed", [
    pytest.param("AKit", "write", "w", "edit", True, id="write-edit"),
    pytest.param("AKit", "write", "w", "shell", True, id="write-shell"),
    pytest.param(None, "write", "w", "shell", False, id="unlisted-write-shell"),
    pytest.param("AKit", "write", "w", "make", False, id="write-not-make"),
    pytest.param("AKit", "run", "r", "make", True, id="run-make"),
    pytest.param("AKit", "run", "r", "make-relative", True, id="run-make-relative"),
    pytest.param("AKit", "run", "r", "make-other-worktree", False, id="run-make-other-worktree-sibling"),
    pytest.param("AKit", "write", "parent-of-worktree", "edit-other-worktree", False, id="parent-of-worktree"),
    pytest.param("AKit", "write", "team-root", "edit-other-worktree", False, id="team-root"),
    pytest.param("AKit", "write", "team-root", "edit-allow-file", False, id="control-team-root-edit"),
    pytest.param("AKit", "write", "team-root", "shell-allow-file", False, id="control-team-root-shell"),
    pytest.param("AKit", "write", "team-dir", "edit-sibling", True, id="control-team-dir-sibling"),
    pytest.param("AKit", "write", "team-dir", "edit-case", False, id="control-case-edit"),
    pytest.param("AKit", "write", "team-dir", "shell-case", False, id="control-case-shell"),
    pytest.param("AKit", "write", "team-dir", "edit-hardlink", False, id="control-hardlink-edit"),
    pytest.param("AKit", "write", "team-dir", "shell-hardlink", False, id="control-hardlink-shell"),
    pytest.param("AKit", "write", "no-grant", "edit-hardlink-free", False, id="control-hardlink-free-edit"),
    pytest.param("AKit", "write", "no-grant", "shell-hardlink-free", False, id="control-hardlink-free-shell"),
    pytest.param("AKit", "write", "no-grant", "edit-hardlink-own", False, id="control-hardlink-own-edit"),
    pytest.param("AKit", "write", "team-dir", "copy-team-dir", True, id="control-folder-copy"),
    pytest.param("AKit", "write", "no-grant", "link-production", False, id="link-production"),
    pytest.param("AKit", "write", "no-grant", "symlink-production", True, id="symlink-production"),
    pytest.param("AKit", "write", "no-grant", "link-own", True, id="link-own"),
    pytest.param("AKit", "write", "team-root", "copy-root-notes", True, id="copy-root-notes"),
    pytest.param("AKit", "write", "team-root", "copy-root-list", False, id="copy-root-list"),
    pytest.param("AKit", "write", "team-root", "remove-root", False, id="remove-root"),
    pytest.param("AKit", "write", "team-root", "ditto-root", False, id="ditto-root"),
    pytest.param("AKit", "write", "team-dir", "remove-team-dir", False, id="control-folder-remove"),
    pytest.param("AKit", "run", "r", "cargo", True, id="run-cargo-build"),
    pytest.param(None, "run", "r", "cargo", False, id="unlisted-run-cargo-build"),
    pytest.param(None, "run", "r", "cargo-alias-build", False, id="unlisted-run-cargo-alias-build"),
    pytest.param(None, "run", "r", "cargo-build-short", False, id="unlisted-run-cargo-build-short"),
    pytest.param(None, "run", "r", "cargo-check-short", False, id="unlisted-run-cargo-check-short"),
    pytest.param(None, "run", "r", "cargo-run-short", False, id="unlisted-run-cargo-run-short"),
    pytest.param("AKit", "run", "r", "npm", True, id="run-npm-root"),
    pytest.param(None, "run", "r", "npm", False, id="unlisted-run-npm-root"),
    pytest.param("AKit", "run", "r", "write", False, id="run-not-write"),
    pytest.param("*", "write", "~/devlop/outside/w", "edit", True, id="wildcard-tilde"),
    pytest.param("BKit", "write", "w", "edit", False, id="other-lane"),
])
def test_decide_allow_list(guard, monkeypatch, table, kind, entry, operation, allowed):
    decide, home, allow_file, cwd, outside = guard.decide, guard.home, guard.allow_file, guard.a, guard.outside
    folder = outside / ("w" if entry.endswith("w") else "r")
    if operation == "make-other-worktree":
        folder = home / "devlop/team-x/workcrews/BKit/repo-BKit/packages/kits/BKit"
        (folder.parent / "AKit").mkdir(parents=True)
        folder.mkdir()
        (folder.parents[2] / ".git").mkdir()
    if operation == "edit-other-worktree":
        wt = home / "devlop/team-x/workcrews/BKit/repo-BKit"
        folder = wt / "packages/kits/BKit/app"
        folder.mkdir(parents=True)
        (wt / ".git").mkdir()
    listed = entry if entry.startswith("~") else str(folder)
    if operation == "edit-other-worktree":
        listed = str(wt.parent if entry == "parent-of-worktree" else home / "devlop/team-x")
    if entry in ("team-root", "team-dir") and operation != "edit-other-worktree":
        listed = str(allow_file.parent.parent if entry == "team-root" else allow_file.parent)
    allow_file.write_text(f'[{json.dumps(table)}]\n{kind} = [{json.dumps(listed)}]\n' if table else "")
    if entry == "no-grant":
        allow_file.write_text('[AKit]\nwrite = []\n')
    file_path = folder / ("f.txt" if operation == "edit-other-worktree" else "nested/f.txt")
    if operation in ("edit-allow-file", "shell-allow-file"):
        file_path = allow_file
    if operation in ("edit-case", "shell-case"):
        file_path = allow_file.parent / "GUARD-ALLOW.TOML"
    if operation in ("edit-hardlink", "shell-hardlink"):
        file_path = allow_file.parent / "x"
        os.link(allow_file, file_path)
    if operation in ("edit-hardlink-free", "shell-hardlink-free", "edit-hardlink-own"):
        file_path = (cwd if operation == "edit-hardlink-own" else home) / "g"
        os.link(allow_file, file_path)
    if operation == "edit-sibling":
        file_path = allow_file.parent / "notes.txt"
    if operation == "copy-team-dir":
        (cwd / "source.txt").write_text("x")
    if operation in ("copy-root-notes", "copy-root-list"):
        (cwd / ("notes.txt" if operation == "copy-root-notes" else "guard-allow.toml")).write_text("x")
    if operation == "ditto-root":
        (cwd / "local-folder").mkdir()
        (cwd / "local-folder/notes.txt").write_text("x")
    if operation in ("link-production", "symlink-production"):
        production = guard.make_production()
        (production / "source.txt").write_text("x")
    if operation == "link-own":
        (cwd / "a").write_text("x")
    if operation == "cargo-alias-build":
        (cwd / ".cargo").mkdir(exist_ok=True)
        (cwd / ".cargo/config.toml").write_text('[alias]\nn = "build"\n')
    quoted_folder = shlex.quote(str(folder))
    team_root = shlex.quote(str(allow_file.parent.parent))
    calls = {
        "edit": ("Edit", {"file_path": str(file_path)}, cwd),
        "edit-other-worktree": ("Edit", {"file_path": str(file_path)}, cwd),
        "edit-allow-file": ("Edit", {"file_path": str(file_path)}, cwd),
        "edit-case": ("Edit", {"file_path": str(file_path)}, cwd),
        "edit-hardlink": ("Edit", {"file_path": str(file_path)}, cwd),
        "edit-hardlink-free": ("Edit", {"file_path": str(file_path)}, cwd),
        "edit-hardlink-own": ("Edit", {"file_path": str(file_path)}, cwd),
        "edit-sibling": ("Edit", {"file_path": str(file_path)}, cwd),
        "write": ("Write", {"file_path": str(file_path)}, cwd),
        "shell": ("Bash", {"command": f"echo x > {shlex.quote(str(file_path))}"}, cwd),
        "shell-allow-file": ("Bash", {"command": f"echo x > {shlex.quote(str(file_path))}"}, cwd),
        "shell-case": ("Bash", {"command": f"echo x > {shlex.quote(str(file_path))}"}, cwd),
        "shell-hardlink": ("Bash", {"command": f"echo x > {shlex.quote(str(file_path))}"}, cwd),
        "shell-hardlink-free": ("Bash", {"command": f"echo x >> {shlex.quote(str(file_path))}"}, cwd),
        "copy-team-dir": ("Bash", {"command": f"cp source.txt {shlex.quote(str(allow_file.parent))}/"}, cwd),
        "link-production": ("Bash", {"command": f"ln {shlex.quote(str(home / 'devlop/codeteam/source.txt'))} b"}, cwd),
        "symlink-production": ("Bash", {"command": f"ln -s {shlex.quote(str(home / 'devlop/codeteam/source.txt'))} b"}, cwd),
        "link-own": ("Bash", {"command": "ln a b"}, cwd),
        "copy-root-notes": ("Bash", {"command": f"cp notes.txt {team_root}/"}, cwd),
        "copy-root-list": ("Bash", {"command": f"cp guard-allow.toml {team_root}/team/"}, cwd),
        "remove-root": ("Bash", {"command": f"rm -r {team_root}"}, cwd),
        "ditto-root": ("Bash", {"command": f"ditto local-folder {team_root}/"}, cwd),
        "remove-team-dir": ("Bash", {"command": f"rm -rf {shlex.quote(str(allow_file.parent))}"}, cwd),
        "make": ("Bash", {"command": f"make zone-test-one DIR={quoted_folder}"}, cwd),
        "make-relative": ("Bash", {"command": "make zone-test-one DIR=sub"}, folder),
        "make-other-worktree": ("Bash", {"command": "make zone-test-one DIR=../AKit"}, folder),
        "cargo": ("Bash", {"command": f"cargo build --manifest-path {quoted_folder}/Cargo.toml"}, cwd),
        "cargo-alias-build": ("Bash", {"command": f"cargo n --manifest-path {quoted_folder}/Cargo.toml"}, cwd),
        "cargo-build-short": ("Bash", {"command": f"cargo b --manifest-path {quoted_folder}/Cargo.toml"}, cwd),
        "cargo-check-short": ("Bash", {"command": f"cargo c --manifest-path {quoted_folder}/Cargo.toml"}, cwd),
        "cargo-run-short": ("Bash", {"command": f"cargo r --manifest-path {quoted_folder}/Cargo.toml"}, cwd),
        "npm": ("Bash", {"command": "npm install"}, folder),
    }
    tool, tool_input, call_cwd = calls[operation]
    result = decide(tool, tool_input, str(call_cwd))
    if allowed:
        assert result is None
    else:
        assert isinstance(result, str)
        if operation in ("cargo-alias-build", "cargo-build-short", "cargo-check-short", "cargo-run-short"):
            assert str(folder) in result


def test_decide_reads_allow_list_on_every_call(guard):
    decide, allow_file, cwd, outside = guard.decide, guard.allow_file, guard.a, guard.outside
    folder = outside / "w"
    file_path = folder / "nested/f.txt"
    allow_file.write_text(f'[AKit]\nwrite = [{json.dumps(str(folder))}]\n')
    assert decide("Edit", {"file_path": str(file_path)}, str(cwd)) is None
    allow_file.write_text('[AKit]\nwrite = []\n')
    assert isinstance(decide("Edit", {"file_path": str(file_path)}, str(cwd)), str)


@pytest.mark.parametrize("case", [
    pytest.param("outside-edit", id="outside-edit-sentence"),
    pytest.param("outside-make", id="outside-make-sentence"),
    pytest.param("outside-make-relative", id="outside-make-relative-sentence"),
    pytest.param("other-lane", id="in-repo-no-sentence"),
    pytest.param("in-repo-listed", id="in-repo-entry-skipped"),
    pytest.param("other-worktree-listed", id="other-worktree-entry-skipped"),
    pytest.param("production-listed", id="production-entry-skipped"),
    pytest.param("production-case-listed", id="production-case-entry-skipped"),
    pytest.param("allow-file", id="allow-file-no-sentence"),
    pytest.param("allowed-edit", id="allowed-edit-audit"),
    pytest.param("mv-lifted-dest-refused-source", id="mv-lifted-dest-refused-source"),
])
def test_mode_pretool_allow_list(guard, capsys, case):
    mode_pretool, home, allow_file = guard.mode_pretool, guard.home, guard.allow_file
    cwd, other, outside = guard.a, guard.b, guard.outside
    if case == "other-worktree-listed":
        wt = home / "devlop/team-x/workcrews/BKit/repo-BKit"
        other = wt / "packages/kits/BKit/app"
        other.mkdir(parents=True)
        (wt / ".git").mkdir()
    if case in ("production-listed", "production-case-listed"):
        production = guard.make_production()
        (production / "x").mkdir()
        other = home / ("devlop/CODETEAM/x" if case == "production-case-listed" else "devlop/codeteam/x")
    path = other / "f.txt" if case in ("other-lane", "in-repo-listed", "other-worktree-listed", "production-listed", "production-case-listed") else outside / "w/nested/f.txt"
    if case == "allow-file":
        path = allow_file
    if case in ("in-repo-listed", "other-worktree-listed", "production-listed", "production-case-listed"):
        allow_file.write_text(f'[AKit]\nwrite = [{json.dumps(str(other))}]\n')
    kind = "write"
    tool, tool_input = "Edit", {"file_path": str(path)}
    if case in ("outside-make", "outside-make-relative"):
        path = outside / "r"
        kind = "run"
        target = os.path.relpath(path, cwd) if case == "outside-make-relative" else str(path)
        tool, tool_input = "Bash", {"command": f"make zone-test-one DIR={shlex.quote(target)}"}
    if case in ("allowed-edit", "mv-lifted-dest-refused-source"):
        allow_file.write_text(f'[AKit]\nwrite = [{json.dumps(str(outside / "w"))}]\n')
        if case == "mv-lifted-dest-refused-source":
            source = outside / "refused/a.txt"
            source.parent.mkdir()
            source.write_text("x")
            path = outside / "w/b"
            tool, tool_input = "Bash", {"command": f"mv {shlex.quote(str(source))} {shlex.quote(str(path))}"}
        try:
            result = mode_pretool({"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd)})
        except SystemExit as exc:
            result = exc.code
        assert result == (2 if case == "mv-lifted-dest-refused-source" else None)
        lines = guard.files.read_text(home / ".claude/audit/hook-events.log").splitlines()
        assert any(line.rsplit(" | ", 1)[-1] == f"guard-allow lifted lane=AKit path={path} kind=write" for line in lines)
        return
    try:
        result = mode_pretool({"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd)})
    except SystemExit as exc:
        result = exc.code
    assert result == 2
    stderr = capsys.readouterr().err.strip()
    if case in ("in-repo-listed", "other-worktree-listed"):
        assert any("guard-allow" in line and str(other) in line for line in stderr.splitlines())
        if case == "other-worktree-listed":
            assert "to team/guard-allow.toml; it takes effect on your next call." not in stderr
    elif case == "production-listed":
        assert any("guard-allow: skipped" in line and str(other) in line for line in stderr.splitlines())
    elif case == "production-case-listed":
        assert any("guard-allow: skipped" in line and str(other.resolve()).casefold() in line.casefold() for line in stderr.splitlines())
    elif case in ("other-lane", "allow-file"):
        assert "to team/guard-allow.toml; it takes effect on your next call." not in stderr
    else:
        assert "Orchestrator" in stderr
        assert str(path) in stderr
        assert f"({kind})" in stderr
        assert "ask Orchestrator to add" in stderr
        assert "to team/guard-allow.toml" in stderr
