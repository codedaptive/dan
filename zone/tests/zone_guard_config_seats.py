import json
from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.check_command import check_command
from dan.model.errors import Denied
from dan.paths.env_name import env_name
from dan.testing.hooks import hook_inputs


REMOTE = "ssh host sh -s < script.sh"


def config_seat(tmp_path, seat):
    swt = tmp_path / "team-x" / "workcrews" / "Widget" / "repo"
    manifest = tmp_path / "team.toml"
    lanes = {"zoned", "walled", "orc-only", "packages-lane"}
    names = {"orc": "orc", "kong": "Kong-X", "designer": "Designer-X", "docs": "Docs-X"}
    env = {env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SESSION'): names.get(seat, "Widget")}
    if seat in lanes:
        env.update(**{env_name('CODETEAM_SWT'): str(swt)}, **{env_name('CODETEAM_ZONE'): "hooks" if seat == "zoned" else "."})
    cwd = swt if seat in lanes else tmp_path
    ctx = Session(**hook_inputs(env, cwd=str(cwd)))
    files = ctx.ports.files
    files.ensure_folder(cwd)
    text = 'orchestrator_owns = ["teams"]\n' if seat == "orc-only" else ""
    text += '[[lanes]]\nname = "Widget"\npath = "."\n'
    text += '[[assistants]]\nname = "Kong-X"\nagent = "spec-guard"\n'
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


def check_config_write(setup, command, refused):
    ctx, cwd, packages_only = setup
    ctx.ports.files.write_text(Path(cwd) / "script.sh", "true\n")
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
        assert (refused if isinstance(refused, str) else "git config write outside the clone") in refusal
    else:
        assert refusal is None
