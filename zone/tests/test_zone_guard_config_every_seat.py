# codechi:test zit
import json

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.check_command import check_command
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


def _seat(tmp_path, seat):
    swt = tmp_path / "team-x" / "workcrews" / "Widget" / "repo"
    manifest = tmp_path / "team.toml"
    lanes = {"zoned", "walled", "orc-only", "packages-lane"}
    names = {"orc": "orc", "kong": "Kong-X", "designer": "Designer-X", "docs": "Docs-X"}
    env = {"CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": names.get(seat, "Widget")}
    if seat in lanes:
        env.update(CODETEAM_SWT=str(swt), CODETEAM_ZONE="hooks" if seat == "zoned" else ".")
    cwd = swt if seat in lanes else tmp_path
    ctx = Session(**hook_inputs(env, cwd=str(cwd)))
    files = ctx.ports.files
    files.ensure_folder(cwd)
    text = 'orchestrator_owns = ["teams"]\n' if seat == "orc-only" else ""
    text += '[[lanes]]\nname = "Widget"\npath = "."\n'
    text += '[[assistants]]\nname = "Designer-X"\nrole = "designer"\n'
    text += '[[assistants]]\nname = "Docs-X"\nagent = "docs"\n'
    files.write_text(manifest, text)
    if seat in lanes:
        team_json = tmp_path / "team-x" / "team" / "team.json"
        files.ensure_folder(team_json.parent)
        lane_data = {"Widget": {"path": "hooks" if seat == "zoned" else "."}}
        if seat == "walled":
            lane_data["Other"] = {"path": "other"}
        files.write_text(team_json, json.dumps({"lanes": lane_data}))
    return ctx, str(cwd), seat in {"packages-lane", "kong", "designer", "docs"}


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("zoned", "git config --global x.y z", True, id="zoned-write"),
    pytest.param("zoned", "git config --global --get user.name", False, id="zoned-read"),
    pytest.param("walled", "git config --global x.y z", True, id="walled-write"),
    pytest.param("walled", "git config --global --get user.name", False, id="walled-read"),
    pytest.param("orc-only", "git config --global x.y z", True, id="orc-only-write"),
    pytest.param("orc-only", "git config --global --get user.name", False, id="orc-only-read"),
    pytest.param("packages-lane", "git config --global x.y z", True, id="packages-lane-write"),
    pytest.param("packages-lane", "git config --global --get user.name", False, id="packages-lane-read"),
    pytest.param("orc", "git config --global x.y z", True, id="orc-write"),
    pytest.param("orc", "git config --global --get user.name", False, id="orc-read"),
    pytest.param("kong", "git config --global x.y z", True, id="kong-write"),
    pytest.param("kong", "git config --global --get user.name", False, id="kong-read"),
    pytest.param("designer", "git config --global x.y z", True, id="designer-write"),
    pytest.param("designer", "git config --global --get user.name", False, id="designer-read"),
    pytest.param("docs", "git config --global x.y z", True, id="docs-write"),
    pytest.param("docs", "git config --global --get user.name", False, id="docs-read"),
    pytest.param("orc", "GIT_CONFIG_GLOBAL=/tmp/g git config x.y z", True, id="orc-env"),
    pytest.param("kong", "GIT_CONFIG_GLOBAL=/tmp/g git config x.y z", True, id="kong-env"),
    pytest.param("designer", "GIT_CONFIG_GLOBAL=/tmp/g git config x.y z", True, id="designer-env"),
    pytest.param("docs", "GIT_CONFIG_GLOBAL=/tmp/g git config x.y z", True, id="docs-env"),
    pytest.param("orc", "parallel git config --global x.y z ::: a", True, id="orc-parallel-config"),
    pytest.param("orc", "awk 'BEGIN{system(\"git config --global x.y z\")}'", True, id="orc-awk-config"),
    pytest.param("orc", "parallel git branch -D zone/x ::: a", False, id="orc-parallel-branch"),
    pytest.param("kong", "parallel git config --global x.y z ::: a", True, id="kong-parallel-config"),
    pytest.param("orc", "parallel 'git config --global x.y z\necho \"' ::: a", True, id="orc-parallel-unclosed"),
    pytest.param("kong", "parallel 'git config --global x.y z\necho \"' ::: a", True, id="kong-parallel-unclosed"),
])
def test_config_write_every_seat(tmp_path, seat, command, refused):
    ctx, cwd, packages_only = _seat(tmp_path, seat)
    try:
        if packages_only:
            check_command(ctx, command, cwd, packages_only=True)
        else:
            ctx.check_command(ctx, command, cwd)
        refusal = None
    except Denied as error:
        refusal = str(error)
    if refused:
        assert refusal is not None
        assert "git config write outside the clone" in refusal
    else:
        assert refusal is None
