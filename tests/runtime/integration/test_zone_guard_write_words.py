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
])
def test_decide_write_words(guard, monkeypatch, operation, grant, allowed):
    decide, _, home, allow_file, cwd, _, outside = guard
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
