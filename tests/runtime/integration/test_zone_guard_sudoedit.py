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
    base = tempfile.TemporaryDirectory(prefix="zone-guard-", dir="/private/tmp")
    request.addfinalizer(base.cleanup)
    home = Path(base.name).resolve()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "GIT_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(home))
    team = home / "devlop/team-x"
    wt = team / "workcrews/AKit/repo-AKit"
    team_json = team / "team/team.json"
    team_json.parent.mkdir(parents=True)
    team_json.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"},
        "BKit": {"path": "packages/kits/BKit"},
    }}))
    a = wt / "packages/kits/AKit/app"
    b = wt / "packages/kits/BKit/app"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    monkeypatch.setenv("CODETEAM_ZONE", "packages/kits/AKit")
    monkeypatch.setenv("CODETEAM_SESSION", "AKit")
    monkeypatch.setenv("CODETEAM_SWT", str(wt))
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            monkeypatch.delitem(sys.modules, name)
    decide = importlib.import_module("zone_guard.decide").decide
    yield decide, a, b
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            sys.modules.pop(name, None)


@pytest.mark.parametrize("command,refused", [
    pytest.param("sudo -e {af}", None, id="sudo-edit-inside"),
    pytest.param("sudo -u bob -e {af}", None, id="sudo-user-edit-inside"),
    pytest.param("sudoedit {af}", None, id="sudoedit-inside"),
    pytest.param("sudo -e {bf}", "f", id="sudo-edit-outside"),
    pytest.param("sudo -u bob -e {bf}", "f", id="sudo-user-edit-outside"),
    pytest.param("sudoedit {bf}", "f", id="sudoedit-outside"),
    pytest.param("sudo -e {af} {bg}", "g", id="sudo-edit-multiple"),
    pytest.param("sudoedit {af} {bg}", "g", id="sudoedit-multiple"),
    pytest.param("sudo -Ee {bf}", "f", id="sudo-combined-Ee"),
    pytest.param("sudo -eu bob {bf}", "f", id="sudo-combined-eu"),
    pytest.param("sudo --edit {bf}", "f", id="sudo-long-edit"),
    pytest.param("sudo -e -- {bf}", "f", id="sudo-edit-end-options"),
    pytest.param("sudo --user=bob -e {bf}", "f", id="sudo-user-equals-edit"),
    pytest.param("sudoedit -u bob {bf}", "f", id="sudoedit-user"),
    pytest.param("sudo -e -- -x", None, id="sudo-edit-dash-inside"),
    pytest.param("sudo -D {b} -e -- -x", "-x", id="sudo-chdir-edit-dash-outside"),
    pytest.param("env -C {b} sudo -e -- -x", "-x", id="env-chdir-sudo-edit-dash-outside"),
    pytest.param("cd {b} && sudo -e -- -x", "-x", id="cd-sudo-edit-dash-outside"),
    pytest.param("cd {b} && sudoedit -- -x", "-x", id="cd-sudoedit-dash-outside"),
    pytest.param("sudoedit -- -x/../../../BKit/app/f", "f", id="sudoedit-dash-traversal"),
    pytest.param("sudo --ed {bf}", "f", id="sudo-edit-prefix-outside"),
    pytest.param("sudo --us bob -e {bf}", "f", id="sudo-user-prefix-outside"),
    pytest.param("sudo --ed {af}", None, id="sudo-edit-prefix-inside"),
    pytest.param("sudo -a bsd -e {bf}", "f", id="sudo-auth-type-short-outside"),
    pytest.param("sudo -c staff -e {bf}", "f", id="sudo-login-class-short-outside"),
    pytest.param("sudo --auth-type bsd -e {bf}", "f", id="sudo-auth-type-long-outside"),
    pytest.param("sudo --login-class staff -e {bf}", "f", id="sudo-login-class-long-outside"),
])
def test_sudo_edit_writes(guard, command, refused):
    decide, a, b = guard
    paths = {"a": a, "b": b, "af": a / "f", "bf": b / "f", "bg": b / "g"}
    result = decide("Bash", {"command": command.format(
        **{key: shlex.quote(str(path)) for key, path in paths.items()}
    )}, str(a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        assert str(b / refused) in result
