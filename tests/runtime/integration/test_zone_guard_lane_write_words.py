import importlib
import json
import os
from pathlib import Path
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
    cwd.mkdir(parents=True)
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
    mode_pretool = importlib.import_module("zone_guard.mode_pretool").mode_pretool
    yield None, mode_pretool, home, team / "team/guard-allow.toml", cwd, None, None
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            sys.modules.pop(name, None)


@pytest.mark.parametrize("command,expected", [
    pytest.param('touch "$(echo x)/f"', 2, id="r1fs-lane-substitution-write"),
    pytest.param("touch f", 0, id="r1fs-lane-plain-write"),
    pytest.param("echo x >&../../BKit/app/out.txt", 2, id="rework-lane-redirect-dup"),
    pytest.param("cp -t ../../BKit/app source.txt", 2, id="rework-lane-cp-target"),
    pytest.param("install -gstaff source.txt ../../BKit/app/out.txt", 2, id="r3-lane-install-group"),
    pytest.param("sed -i --expression=s/a/b/ ../../BKit/app/out.txt", 2, id="rework-lane-sed-expression"),
])
def test_pretool_lane_write_words(guard, command, expected):
    _, mode_pretool, _, allow_file, cwd, _, _ = guard
    allow_file.write_text('[AKit]\nwrite = []\n')
    (cwd / "source.txt").write_text("a\n")
    other = cwd.parents[1] / "BKit/app"
    other.mkdir(parents=True)
    (other / "out.txt").write_text("a\n")
    if expected == 0:
        assert mode_pretool({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}) is None
        return
    with pytest.raises(SystemExit) as exc:
        mode_pretool({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)})
    assert exc.value.code == expected
