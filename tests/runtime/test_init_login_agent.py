# codechi:test zut
import plistlib
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("path,label,arguments,login", [
    ("/agents/com.codeteam.dan.team.login.plist", "com.codeteam.dan.team.login",
     ["/python", "/tools/v2/bin/codeteam2", "up", "/manifests/team.toml", "--resume", "--if-was-up"], True),
    ("/agents/com.codeteam.dan.team.minute.plist", "com.codeteam.dan.team.minute",
     ["/python", "/tools/v2/bin/codeteam2", "ensure-loop", "/manifests/team.toml"], False),
], ids=["login", "minute"])
def test_write_login_agents(path, label, arguments, login, runtime_session, shared_files):
    from dan.runtime.init.write_login_agents import write_login_agents

    assert write_login_agents(runtime_session.ports, Path("/manifests/team.toml")) == [
        Path("/agents/com.codeteam.dan.team.login.plist"),
        Path("/agents/com.codeteam.dan.team.minute.plist"),
    ]
    plist = plistlib.loads(shared_files.read_bytes(Path(path)))
    assert plist["Label"] == label
    assert plist["ProgramArguments"] == arguments
    assert plist["EnvironmentVariables"] == {
        "PATH": "/opt/homebrew/bin:/home/user/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"}
    assert plist["ProcessType"] == "Interactive"
    if login:
        assert plist["RunAtLoad"] is True
        assert "StartInterval" not in plist
    else:
        assert plist["StartInterval"] == 60
        assert plist.get("RunAtLoad", False) is False


@pytest.mark.parametrize("dry_run,refused", [(True, False), (False, False), (False, True)],
                         ids=["dry", "live", "live-refused"])
def test_cmd_teardown(dry_run, refused, runtime_session, shared_files, capsys):
    paths = [Path("/agents/com.codeteam.dan.team.login.plist"),
             Path("/agents/com.codeteam.dan.team.minute.plist")]
    shared_files.ensure_folder(Path("/agents"))
    for path in paths:
        shared_files.write_text(path, "agent")
    shared_files.ensure_folder(Path("/state"))
    shared_files.write_text(Path("/state/team.json"), '{"created_worktrees": []}')
    team = SimpleNamespace(team_file=Path("/state/team.json"), sessions_file=Path("/state/sessions.json"),
                           product="team", root=Path("/root"), home=Path("/home"),
                           manifest=Path("/manifests/team.toml"), repo=Path("/repo"),
                           restart_file=lambda: Path("/root/restart"), staff=lambda: [], tiers=lambda: [], pins=[],
                           tier_dir=lambda tier: Path("/root") / tier)
    runtime_session.ports.which = lambda name: None
    launchd = runtime_session.ports.launchd
    if refused:
        launchd.refuse_unload.add("com.codeteam.dan.team.minute")
        launchd.loaded["com.codeteam.dan.team.minute"] = True
    unload, present = launchd.unload, []
    launchd.unload = lambda label, **kw: present.append(shared_files.exists(Path(f"/agents/{label}.plist"))) or \
        unload(label, **kw)
    runtime_session.cmd_teardown(team, SimpleNamespace(dry_run=dry_run))
    output = capsys.readouterr().out.splitlines()
    if dry_run:
        assert launchd.actions == []
    else:
        assert present == [True, True]
        assert ("bootout", "com.codeteam.dan.team.login") in launchd.actions
        assert ("bootout", "com.codeteam.dan.team.minute") in launchd.actions
    if refused:
        assert "  com.codeteam.dan.team.minute: still loaded" in output
    for path in paths:
        assert shared_files.exists(path) is dry_run
        if dry_run:
            assert f"  would remove {path}" in output
