# codechi:test rit
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os

import pytest


@pytest.fixture
def guard(monkeypatch, request, tmp_path, session_for_guard):
    home = tmp_path.resolve()
    for key in list(os.environ):
        if key.startswith((*INHERITED_PREFIXES, "GIT_")):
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
    monkeypatch.setenv(env_name('CODETEAM_ZONE'), "packages/kits/AKit")
    monkeypatch.setenv(env_name('CODETEAM_SESSION'), "AKit")
    monkeypatch.setenv(env_name('CODETEAM_SWT'), str(wt))
    monkeypatch.setenv(env_name('CODETEAM_HOME'), str(wt))
    from dan.hooks.zone_guard.mode_pretool import mode_pretool as judge

    def mode_pretool(*args):
        return judge(session_for_guard(home), *args)

    yield None, mode_pretool, home, team / "team/guard-allow.toml", cwd, None, None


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
