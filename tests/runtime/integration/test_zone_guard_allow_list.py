import importlib
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile

import pytest


@pytest.fixture
def guard(monkeypatch, request):
    base = tempfile.TemporaryDirectory(prefix="zone-guard-allow-", dir="/private/tmp")
    request.addfinalizer(base.cleanup)
    home = Path(base.name).resolve()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "GIT_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(home))
    team = home / "devlop/team-x"
    wt = team / "workcrews/AKit/repo-AKit"
    team_file = team / "team/team.json"
    team_file.parent.mkdir(parents=True)
    team_file.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"},
        "BKit": {"path": "packages/kits/BKit"},
    }}))
    cwd = wt / "packages/kits/AKit/app"
    other = wt / "packages/kits/BKit/app"
    outside = home / "devlop/outside"
    for folder in (cwd, other, outside / "w", outside / "r/sub"):
        folder.mkdir(parents=True)
    (outside / "r/package.json").write_text("{}")
    monkeypatch.setenv("CODETEAM_ZONE", "packages/kits/AKit")
    monkeypatch.setenv("CODETEAM_SESSION", "AKit")
    monkeypatch.setenv("CODETEAM_SWT", str(wt))
    monkeypatch.setenv("CODETEAM_HOME", str(wt))
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            monkeypatch.delitem(sys.modules, name)
    decide = importlib.import_module("zone_guard.decide").decide
    mode_pretool = importlib.import_module("zone_guard.mode_pretool").mode_pretool
    yield decide, mode_pretool, home, team / "team/guard-allow.toml", cwd, other, outside
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            sys.modules.pop(name, None)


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
    pytest.param("AKit", "write", "team-dir", "edit-allow-file", False, id="control-team-dir-edit"),
    pytest.param("AKit", "write", "team-dir", "shell-allow-file", False, id="control-team-dir-shell"),
    pytest.param("AKit", "write", "team-dir", "edit-sibling", True, id="control-team-dir-sibling"),
    pytest.param("AKit", "write", "team-dir", "edit-case", False, id="control-case-edit"),
    pytest.param("AKit", "write", "team-dir", "shell-case", False, id="control-case-shell"),
    pytest.param("AKit", "write", "team-dir", "edit-hardlink", False, id="control-hardlink-edit"),
    pytest.param("AKit", "write", "team-dir", "shell-hardlink", False, id="control-hardlink-shell"),
    pytest.param("AKit", "write", "no-grant", "edit-hardlink-free", False, id="control-hardlink-free-edit"),
    pytest.param("AKit", "write", "no-grant", "shell-hardlink-free", False, id="control-hardlink-free-shell"),
    pytest.param("AKit", "write", "no-grant", "edit-hardlink-own", False, id="control-hardlink-own-edit"),
    pytest.param("AKit", "write", "team-dir", "copy-team-dir", True, id="control-folder-copy"),
    pytest.param("AKit", "write", "no-grant", "var-redirect-list", False, id="var-redirect-list"),
    pytest.param("AKit", "write", "no-grant", "var-copy-list", False, id="var-copy-list"),
    pytest.param("AKit", "write", "no-grant", "var-unset-list", False, id="var-unset-list"),
    pytest.param("AKit", "write", "no-grant", "var-redirect-other", False, id="var-redirect-other"),
    pytest.param("AKit", "write", "no-grant", "var-copy-other", False, id="var-copy-other"),
    pytest.param("AKit", "write", "no-grant", "var-redirect-own", True, id="var-redirect-own"),
    pytest.param("AKit", "write", "w", "var-redirect-granted", True, id="var-redirect-granted"),
    pytest.param("AKit", "write", "no-grant", "link-production", False, id="link-production"),
    pytest.param("AKit", "write", "no-grant", "symlink-production", True, id="symlink-production"),
    pytest.param("AKit", "write", "no-grant", "link-own", True, id="link-own"),
    pytest.param("AKit", "write", "team-root", "copy-root-notes", True, id="copy-root-notes"),
    pytest.param("AKit", "write", "team-root", "glob-copy", False, id="glob-copy-list"),
    pytest.param("AKit", "write", "team-root", "glob-move", False, id="glob-move-list"),
    pytest.param("AKit", "write", "team-root", "glob-redirect", False, id="glob-redirect-list"),
    pytest.param("AKit", "write", "team-root", "glob-folder", False, id="glob-folder-list"),
    pytest.param("AKit", "write", "w", "glob-copy-granted", True, id="glob-copy-granted"),
    pytest.param("AKit", "write", "team-root", "brace-copy", False, id="brace-copy-list"),
    pytest.param("AKit", "write", "team-root", "brace-remove", False, id="brace-remove-list"),
    pytest.param("AKit", "write", "team-root", "brace-redirect", False, id="brace-redirect-list"),
    pytest.param("AKit", "write", "w", "brace-copy-granted", True, id="brace-copy-granted"),
    pytest.param("AKit", "write", "w", "brace-touch-other", False, id="brace-touch-other"),
    pytest.param("AKit", "write", "team-root", "backtick-redirect", False, id="backtick-redirect-list"),
    pytest.param("AKit", "write", "team-root", "backtick-copy", False, id="backtick-copy-list"),
    pytest.param("AKit", "write", "team-root", "copy-root-list", False, id="copy-root-list"),
    pytest.param("AKit", "write", "team-root", "remove-root", False, id="remove-root"),
    pytest.param("AKit", "write", "team-root", "ditto-root", False, id="ditto-root"),
    pytest.param("AKit", "write", "team-dir", "remove-team-dir", False, id="control-folder-remove"),
    pytest.param("AKit", "run", "r", "cargo", True, id="run-cargo-build"),
    pytest.param(None, "run", "r", "cargo", False, id="unlisted-run-cargo-build"),
    pytest.param("AKit", "run", "r", "npm", True, id="run-npm-root"),
    pytest.param(None, "run", "r", "npm", False, id="unlisted-run-npm-root"),
    pytest.param("AKit", "run", "r", "write", False, id="run-not-write"),
    pytest.param("*", "write", "~/devlop/outside/w", "edit", True, id="wildcard-tilde"),
    pytest.param("BKit", "write", "w", "edit", False, id="other-lane"),
])
def test_decide_allow_list(guard, monkeypatch, table, kind, entry, operation, allowed):
    decide, _, home, allow_file, cwd, _, outside = guard
    monkeypatch.delenv("NOPE_UNSET", raising=False)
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
    if operation in ("copy-team-dir", "var-copy-list", "var-copy-other"):
        (cwd / "source.txt").write_text("x")
    if operation in ("copy-root-notes", "copy-root-list"):
        (cwd / ("notes.txt" if operation == "copy-root-notes" else "guard-allow.toml")).write_text("x")
    if operation == "ditto-root":
        (cwd / "local-folder").mkdir()
        (cwd / "local-folder/notes.txt").write_text("x")
    if operation in ("link-production", "symlink-production"):
        production = home / "devlop/codeteam"
        (production / ".git").mkdir(parents=True)
        (production / "source.txt").write_text("x")
    if operation == "link-own":
        (cwd / "a").write_text("x")
    stage = cwd / "staged"
    stage.mkdir()
    for path in (stage / "guard-allow.toml", stage / "notes.txt", stage / "a", stage / "a.txt", stage / "b.txt", cwd / "f", allow_file.parent / "source.txt"):
        path.write_text("x")
    quoted_folder = shlex.quote(str(folder))
    team_root = shlex.quote(str(allow_file.parent.parent))
    own_var = "$HOME/devlop/team-x/workcrews/AKit/repo-AKit/packages/kits/AKit/app"
    other_var = "$HOME/devlop/team-x/workcrews/AKit/repo-AKit/packages/kits/BKit/app"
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
        "var-redirect-list": ("Bash", {"command": "echo x > $HOME/devlop/team-x/team/guard-allow.toml"}, cwd),
        "var-copy-list": ("Bash", {"command": "cp source.txt $HOME/devlop/team-x/team/guard-allow.toml"}, cwd),
        "var-unset-list": ("Bash", {"command": "echo x > $NOPE_UNSET/guard-allow.toml"}, cwd),
        "var-redirect-other": ("Bash", {"command": f"echo x > {other_var}/f"}, cwd),
        "var-copy-other": ("Bash", {"command": f"cp source.txt {other_var}/"}, cwd),
        "var-redirect-own": ("Bash", {"command": f"echo x > {own_var}/f"}, cwd),
        "var-redirect-granted": ("Bash", {"command": "echo x > $HOME/devlop/outside/w/f"}, cwd),
        "link-production": ("Bash", {"command": f"ln {shlex.quote(str(home / 'devlop/codeteam/source.txt'))} b"}, cwd),
        "symlink-production": ("Bash", {"command": f"ln -s {shlex.quote(str(home / 'devlop/codeteam/source.txt'))} b"}, cwd),
        "link-own": ("Bash", {"command": "ln a b"}, cwd),
        "copy-root-notes": ("Bash", {"command": f"cp notes.txt {team_root}/"}, cwd),
        "glob-copy": ("Bash", {"command": f"cp staged/* {team_root}/team/"}, cwd),
        "glob-move": ("Bash", {"command": f"mv staged/* {team_root}/team/"}, cwd),
        "glob-redirect": ("Bash", {"command": f"echo x > {team_root}/team/guard-*.toml"}, cwd),
        "glob-folder": ("Bash", {"command": f"cp f {shlex.quote(str(home / 'devlop'))}/team-*/team/guard-allow.toml"}, cwd),
        "glob-copy-granted": ("Bash", {"command": f"cp staged/*.txt {quoted_folder}/"}, cwd),
        "brace-copy": ("Bash", {"command": f"cp staged/{{a,guard-allow.toml}} {team_root}/team/"}, cwd),
        "brace-remove": ("Bash", {"command": f"rm {team_root}/team/{{guard-allow.toml,x}}"}, cwd),
        "brace-redirect": ("Bash", {"command": f"echo x > {team_root}/{{team,y}}/guard-allow.toml"}, cwd),
        "brace-copy-granted": ("Bash", {"command": f"cp staged/{{a,b}}.txt {quoted_folder}/"}, cwd),
        "brace-touch-other": ("Bash", {"command": f"touch {{{cwd}/x,{cwd.parents[1]}/BKit/app/y}}"}, cwd),
        "backtick-redirect": ("Bash", {"command": f"echo x > `echo {team_root}/team`/guard-allow.toml"}, cwd),
        "backtick-copy": ("Bash", {"command": "cp source.txt `pwd`/guard-allow.toml"}, allow_file.parent),
        "copy-root-list": ("Bash", {"command": f"cp guard-allow.toml {team_root}/team/"}, cwd),
        "remove-root": ("Bash", {"command": f"rm -r {team_root}"}, cwd),
        "ditto-root": ("Bash", {"command": f"ditto local-folder {team_root}/"}, cwd),
        "remove-team-dir": ("Bash", {"command": f"rm -rf {shlex.quote(str(allow_file.parent))}"}, cwd),
        "make": ("Bash", {"command": f"make zone-test-one DIR={quoted_folder}"}, cwd),
        "make-relative": ("Bash", {"command": "make zone-test-one DIR=sub"}, folder),
        "make-other-worktree": ("Bash", {"command": "make zone-test-one DIR=../AKit"}, folder),
        "cargo": ("Bash", {"command": f"cargo build --manifest-path {quoted_folder}/Cargo.toml"}, cwd),
        "npm": ("Bash", {"command": "npm install"}, folder),
    }
    tool, tool_input, call_cwd = calls[operation]
    result = decide(tool, tool_input, str(call_cwd))
    if allowed:
        assert result is None
    else:
        assert isinstance(result, str)


def test_decide_reads_allow_list_on_every_call(guard):
    decide, _, _, allow_file, cwd, _, outside = guard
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
    _, mode_pretool, home, allow_file, cwd, other, outside = guard
    if case == "other-worktree-listed":
        wt = home / "devlop/team-x/workcrews/BKit/repo-BKit"
        other = wt / "packages/kits/BKit/app"
        other.mkdir(parents=True)
        (wt / ".git").mkdir()
    if case in ("production-listed", "production-case-listed"):
        production = home / "devlop/codeteam"
        (production / "x").mkdir(parents=True)
        (production / ".git").mkdir()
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
        lines = (home / ".claude/audit/hook-events.log").read_text().splitlines()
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
        assert stderr.endswith(
            f"If this lane needs it, ask Orc-X to add {path} ({kind}) "
            "to team/guard-allow.toml; it takes effect on your next call."
        )
