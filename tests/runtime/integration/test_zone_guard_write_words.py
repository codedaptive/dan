import importlib
import json
import os
from pathlib import Path
import shlex
import subprocess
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


def test_glob_matches_recursive_relative_slash(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
    glob_matches = importlib.import_module("glob_matches").glob_matches
    (tmp_path / "a/b").mkdir(parents=True)
    (tmp_path / ".hidden").mkdir()
    (tmp_path / "file").touch()

    assert glob_matches("**/", str(tmp_path)) == ["./", "a/", "a/b/"]


@pytest.mark.parametrize("operation,grant,allowed", [
    pytest.param("var-redirect-list", "no-grant", False, id="var-redirect-list"),
    pytest.param("var-copy-list", "no-grant", False, id="var-copy-list"),
    pytest.param("var-unset-list", "no-grant", False, id="var-unset-list"),
    pytest.param("var-redirect-other", "no-grant", False, id="var-redirect-other"),
    pytest.param("var-copy-other", "no-grant", False, id="var-copy-other"),
    pytest.param("var-redirect-own", "no-grant", True, id="var-redirect-own"),
    pytest.param("var-redirect-granted", "w", True, id="var-redirect-granted"),
    pytest.param("glob-copy", "team-root", False, id="glob-copy-list"),
    pytest.param("glob-move", "team-root", False, id="glob-move-list"),
    pytest.param("glob-redirect", "team-root", False, id="glob-redirect-list"),
    pytest.param("glob-folder", "team-root", False, id="glob-folder-list"),
    pytest.param("glob-copy-granted", "w", True, id="glob-copy-granted"),
    pytest.param("brace-copy", "team-root", False, id="brace-copy-list"),
    pytest.param("brace-remove", "team-root", False, id="brace-remove-list"),
    pytest.param("brace-redirect", "team-root", False, id="brace-redirect-list"),
    pytest.param("brace-copy-granted", "w", True, id="brace-copy-granted"),
    pytest.param("brace-touch-other", "w", False, id="brace-touch-other"),
    pytest.param("backtick-redirect", "team-root", False, id="backtick-redirect-list"),
    pytest.param("backtick-copy", "team-root", False, id="backtick-copy-list"),
    pytest.param("brace-production-unset", "no-grant", False, id="brace-production-unset"),
    pytest.param("var-assigned-list", "no-grant", False, id="var-assigned-list"),
    pytest.param("var-unset-redirect", "no-grant", False, id="var-unset-redirect"),
    pytest.param("backtick-redirect-own", "no-grant", False, id="backtick-redirect-own"),
    pytest.param("var-unset-copy", "no-grant", False, id="var-unset-copy"),
    pytest.param("glob-own-matched", "no-grant", True, id="glob-own-matched"),
    pytest.param("glob-own-unmatched", "no-grant", False, id="glob-own-unmatched"),
    pytest.param("write-tool-literal", "no-grant", True, id="write-tool-literal-brackets"),
    pytest.param("unknown-cd-glob-touch", "w", False, id="unknown-cd-glob-touch"),
    pytest.param("unknown-cd-glob-redirect", "w", False, id="unknown-cd-glob-redirect"),
    pytest.param("unknown-cd-glob-read", "w", True, id="unknown-cd-glob-read"),
    pytest.param("recursive-glob-other", "w", False, id="recursive-glob-other"),
    pytest.param("recursive-glob-own", "w", True, id="recursive-glob-own"),
    pytest.param("unknown-cd-touch", "no-grant", False, id="unknown-cd-touch"),
    pytest.param("sudo-login-touch", "no-grant", False, id="sudo-login-touch"),
    pytest.param("sudo-root-touch", "no-grant", False, id="sudo-root-touch"),
    pytest.param("multi-cd-touch", "no-grant", False, id="multi-cd-touch"),
    pytest.param("own-cd-touch", "no-grant", True, id="own-cd-touch"),
    pytest.param("unknown-cd-read", "no-grant", True, id="unknown-cd-read"),
    pytest.param("recursive-glob-cap", "no-grant", False, id="recursive-glob-cap"),
    pytest.param("recursive-folder-cap", "no-grant", False, id="recursive-folder-cap"),
    pytest.param("recursive-folder-under-cap", "no-grant", True, id="recursive-folder-under-cap"),
    pytest.param("recursive-glob-symlink-outside", "no-grant", False, id="recursive-glob-symlink-outside"),
    pytest.param("recursive-glob-symlink-loop", "no-grant", True, id="recursive-glob-symlink-loop"),
])
def test_decide_write_words(guard, monkeypatch, operation, grant, allowed):
    decide, _, home, allow_file, cwd, other, outside = guard
    monkeypatch.delenv("NOPE_UNSET", raising=False)
    monkeypatch.delenv("NOPE", raising=False)
    monkeypatch.delenv("F", raising=False)
    folder = outside / "w"
    listed = allow_file.parent.parent if grant == "team-root" else folder
    allow_file.write_text(
        f'[AKit]\nwrite = [{json.dumps(str(listed))}]\n' if grant != "no-grant"
        else '[AKit]\nwrite = []\n'
    )
    (cwd / "source.txt").write_text("x")
    stage = cwd / "staged"
    stage.mkdir()
    for path in (stage / "guard-allow.toml", stage / "notes.txt", stage / "a", stage / "a.txt", stage / "b.txt", cwd / "f", cwd / "match.txt", allow_file.parent / "source.txt"):
        path.write_text("x")
    if operation in ("recursive-glob-other", "recursive-glob-own"):
        nested = (other / "deep/one/app/f" if operation == "recursive-glob-other"
                  else cwd / "deep/one/f")
        nested.parent.mkdir(parents=True)
        nested.touch()
        if operation == "recursive-glob-own":
            (cwd / "deep/f").touch()
        root = cwd.parents[1] if operation == "recursive-glob-other" else cwd
        suffix = "/**/app/f" if operation == "recursive-glob-other" else "/**/f"
        expansion = subprocess.run(["zsh", "-c", f"echo {shlex.quote(str(root))}{suffix}"],
                                   capture_output=True, text=True, check=True)
        assert str(nested) in expansion.stdout.split()
    if operation == "recursive-glob-cap":
        many = cwd / "many"
        many.mkdir()
        for i in range(1001):
            (many / f"f{i}").write_text("")
    elif operation in ("recursive-folder-cap", "recursive-folder-under-cap"):
        monkeypatch.setattr(importlib.import_module("glob_matches"), "FOLDER_CAP", 5, raising=False)
        root = cwd / "budget"
        root.mkdir()
        for i in range(8 if operation == "recursive-folder-cap" else 1):
            (root / f"dir{i}").mkdir()
        if operation == "recursive-folder-under-cap":
            (root / "dir0/f").touch()
    elif operation == "recursive-glob-symlink-outside":
        links = cwd / "links-only"
        links.mkdir()
        (folder / "f").touch()
        (links / "external").symlink_to(folder, target_is_directory=True)
    elif operation == "recursive-glob-symlink-loop":
        nested = cwd / "loop/deep"
        nested.mkdir(parents=True)
        (nested / "g").touch()
        (nested / "back").symlink_to(nested.parent, target_is_directory=True)
    production = home / "devlop/codeteam"
    (production / ".git").mkdir(parents=True)
    quoted_folder = shlex.quote(str(folder))
    team_root = shlex.quote(str(allow_file.parent.parent))
    own_var = "$HOME/devlop/team-x/workcrews/AKit/repo-AKit/packages/kits/AKit/app"
    other_var = "$HOME/devlop/team-x/workcrews/AKit/repo-AKit/packages/kits/BKit/app"
    calls = {
        "var-redirect-list": ("echo x > $HOME/devlop/team-x/team/guard-allow.toml", cwd),
        "var-copy-list": ("cp source.txt $HOME/devlop/team-x/team/guard-allow.toml", cwd),
        "var-unset-list": ("echo x > $NOPE_UNSET/guard-allow.toml", cwd),
        "var-redirect-other": (f"echo x > {other_var}/f", cwd),
        "var-copy-other": (f"cp source.txt {other_var}/", cwd),
        "var-redirect-own": (f"echo x > {own_var}/f", cwd),
        "var-redirect-granted": ("echo x > $HOME/devlop/outside/w/f", cwd),
        "glob-copy": (f"cp staged/* {team_root}/team/", cwd),
        "glob-move": (f"mv staged/* {team_root}/team/", cwd),
        "glob-redirect": (f"echo x > {team_root}/team/guard-*.toml", cwd),
        "glob-folder": (f"cp f {shlex.quote(str(home / 'devlop'))}/team-*/team/guard-allow.toml", cwd),
        "glob-copy-granted": (f"cp staged/*.txt {quoted_folder}/", cwd),
        "brace-copy": (f"cp staged/{{a,guard-allow.toml}} {team_root}/team/", cwd),
        "brace-remove": (f"rm {team_root}/team/{{guard-allow.toml,x}}", cwd),
        "brace-redirect": (f"echo x > {team_root}/{{team,y}}/guard-allow.toml", cwd),
        "brace-copy-granted": (f"cp staged/{{a,b}}.txt {quoted_folder}/", cwd),
        "brace-touch-other": (f"touch {{{cwd}/x,{cwd.parents[1]}/BKit/app/y}}", cwd),
        "backtick-redirect": (f"echo x > `echo {team_root}/team`/guard-allow.toml", cwd),
        "backtick-copy": ("cp source.txt `pwd`/guard-allow.toml", allow_file.parent),
        "brace-production-unset": (f"touch {{{production}/x,$NOPE}}", cwd),
        "var-assigned-list": (f"F={shlex.quote(str(allow_file))}; echo x > $F", cwd),
        "var-unset-redirect": ("echo x > $NOPE_UNSET/f", cwd),
        "backtick-redirect-own": ("echo x > `pwd`/f", cwd),
        "var-unset-copy": ("cp source.txt $NOPE_UNSET/", cwd),
        "glob-own-matched": (f"touch {shlex.quote(str(cwd))}/*.txt", cwd),
        "glob-own-unmatched": (f"touch {shlex.quote(str(cwd))}/*.missing", cwd),
        "unknown-cd-glob-touch": ("cd $NOPE && touch *.txt", cwd),
        "unknown-cd-glob-redirect": ("cd $NOPE && echo x > guard-*.toml", cwd),
        "unknown-cd-glob-read": ("cd $NOPE && ls *.txt", cwd),
        "recursive-glob-other": (f"touch {shlex.quote(str(cwd.parents[1]))}/**/app/f", cwd),
        "recursive-glob-own": (f"touch {shlex.quote(str(cwd))}/**/f", cwd),
        "unknown-cd-touch": ("cd $NOPE && touch f", cwd),
        "sudo-login-touch": ("sudo -i touch f", cwd),
        "sudo-root-touch": ("sudo -R / touch f", cwd),
        "multi-cd-touch": ("cd a b && touch f", cwd),
        "own-cd-touch": (f"cd {shlex.quote(str(cwd))} && touch f", cwd),
        "unknown-cd-read": ("cd $NOPE && ls", cwd),
        "recursive-glob-cap": (f"touch {shlex.quote(str(cwd / 'many'))}/**/f*", cwd),
        "recursive-folder-cap": (f"touch {shlex.quote(str(cwd / 'budget'))}/**/zzz", cwd),
        "recursive-folder-under-cap": (f"touch {shlex.quote(str(cwd / 'budget'))}/**/f", cwd),
        "recursive-glob-symlink-outside": (f"touch {shlex.quote(str(cwd / 'links-only'))}/**/f", cwd),
        "recursive-glob-symlink-loop": (f"touch {shlex.quote(str(cwd / 'loop'))}/**/g", cwd),
    }
    if operation == "write-tool-literal":   # a tool's path is literal: `[id]` names a folder, not a pattern
        result = decide("Write", {"file_path": str(cwd / "[id]/page.tsx")}, str(cwd))
    else:
        command, call_cwd = calls[operation]
        result = decide("Bash", {"command": command}, str(call_cwd))
    if allowed:
        assert result is None
    else:
        assert isinstance(result, str)
        if operation == "recursive-glob-cap":
            assert "1000" in result
        elif operation == "recursive-folder-cap":
            assert "5" in result.split("`: ", 1)[-1]
        elif operation == "recursive-glob-symlink-outside":
            assert str(folder) not in result


@pytest.mark.parametrize("folder_kind,command,allowed", [
    pytest.param("symlink", "touch '{a,b}/f'", False, id="symlink-touch-refused"),
    pytest.param("symlink", "cp source.txt '{a,b}/'", False, id="symlink-copy-refused"),
    pytest.param("directory", "touch '{a,b}/f'", True, id="directory-touch-allowed"),
])
def test_decide_literal_brace_write_words(guard, folder_kind, command, allowed):
    decide, _, _, allow_file, cwd, other, _ = guard
    allow_file.write_text('[AKit]\nwrite = []\n')
    (cwd / "a").mkdir()
    (cwd / "b").mkdir()
    (cwd / "source.txt").write_text("x")
    if folder_kind == "symlink":
        (cwd / "{a,b}").symlink_to(other, target_is_directory=True)
    else:
        (cwd / "{a,b}").mkdir()

    result = decide("Bash", {"command": command}, str(cwd))
    if allowed:
        assert result is None
    else:
        assert isinstance(result, str) and str(other) in result
