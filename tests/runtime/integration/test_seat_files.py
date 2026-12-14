"""Seat file lists describe the files a rendered team reads, by reload consequence."""
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", ["rendered", "rule-change", "command-change", "agent-change", "hook-change",
                                  "seat-isolation", "matches-launch", "model-change", "effort-change", "no-role-file",
                                  "unmapped-entry", "v2-seat-runtime", "v2-seat-orc", "v2-matches-launch",
                                  "v2-assistant", "non-seat"])
def test_seat_files(runtime_codeteam, v55_zone_team, tmp_path, load_session_module, monkeypatch, case):
    source = tmp_path / "claude-source"
    for name in ("rules/z.md", "rules/a.md", "skills/example/SKILL.md", "agents/worker.md", "settings.json",
                 "commands/c.md", "hooks/h.sh"):
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("original\n")
    helper = tmp_path / "helper"
    (helper / ".claude/agents").mkdir(parents=True)
    (helper / ".claude/agents/private.md").write_text("private\n")
    manifest = v55_zone_team.team.manifest
    manifest.write_text('lane_model = "old-model"\nlane_effort = "low"\n'
                        'lane_permission_mode = "acceptEdits"\nisolate = true\n' + manifest.read_text())
    with manifest.open("a") as f:
        f.write(f'\n[[assistants]]\nname = "Helper"\nrole = "designer"\nhome = {json.dumps(str(helper))}\n'
                + ('external = true\n' if case == "v2-assistant" else '')
                + '\n[env]\nCUSTOM_SEAT_VAR = "from-manifest"\n')
    team = runtime_codeteam.Team(manifest)
    v55_zone_team.workspace(ours=False)
    runtime_codeteam.cmd_init(team, SimpleNamespace(all_lanes=False, lanes="runtime", dry_run=False))
    tool = Path(__file__).resolve().parents[3]

    def listing():
        result = subprocess.run(["/opt/homebrew/bin/python3", str(tool / "bin/codeteam"),
                                 "seat-files", str(manifest)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    before = listing()
    assert before["team"] == "p"
    assert set(before["seats"]) == {"orc", "Helper", "runtime", "Docs"}
    seats = before["seats"]
    if case.startswith("v2-") or case == "non-seat":
        (team.home / "v2").mkdir(exist_ok=True)
        (team.home / "v2/up").write_text("up\n")
        if case == "non-seat":
            result = subprocess.run(["/opt/homebrew/bin/python3", str(tool / "bin/codeteam"),
                                     "seat-files", str(manifest), "nosuch"], capture_output=True, text=True)
            assert result.returncode != 0 and "nosuch" in result.stderr
            return
        seats = listing()["seats"]
        name = case.removeprefix("v2-seat-") if case.startswith("v2-seat-") else (
            "Helper" if case == "v2-assistant" else "runtime")
        expression = ("t.seat_env(s)" if case.startswith("v2-seat-") else
                      "s is None" if case == "v2-assistant" else "t.write_launch_script(s)[0].read_text()")
        oracle = subprocess.run(["/opt/homebrew/bin/python3", "-c",
                                 "import json, sys; sys.path.insert(0, sys.argv[1]); "
                                 "from codeteam2.program import open_team as Team; t = Team(sys.argv[2]); "
                                 "s = t.session(sys.argv[3]); print(json.dumps(" + expression + "))",
                                 str(tool / "v2"), str(manifest), name], capture_output=True, text=True, check=True)
        expected = json.loads(oracle.stdout)
        if case.startswith("v2-seat-"):
            assert seats[name]["restart"]["env"] == expected
            return
        if case == "v2-assistant":
            assert expected is True
            assert seats[name]["restart"]["env"] == before["seats"][name]["restart"]["env"]
            return
    if case == "rendered":
        for name, cwd in (("orc", tmp_path / "repo"), ("runtime", v55_zone_team.zone)):
            files = seats[name]
            claude = cwd / ".claude"
            assert files["reread"] == {
                "role": [str(v55_zone_team.root / "team/roles" / f"{name}.md")],
                "rules": [str(claude / "rules/a.md"), str(claude / "rules/z.md")],
                "skills": [str(claude / "skills/example/SKILL.md")],
                "commands": [str(claude / "commands/c.md")],
            }
            assert files["restart"]["agents"] == [str(claude / "agents/worker.md")]
            assert files["restart"]["settings"] == [str(claude / "settings.json")]
            assert files["restart"]["mcp"] == [str(tool / "mcp.json")]
            env = files["restart"]["env"]
            exports = env["exports"]
            assert ["CLAUDE_CODE_FORK_SUBAGENT", "0"] in exports
            assert ["CUSTOM_SEAT_VAR", "from-manifest"] in exports
            assert ["CODETEAM_SESSION", name] in exports
            if name == "runtime":
                assert ["MAKEFILES", str(tool / "zone/zone.mk")] in exports
            else:
                assert all(key != "CODETEAM_ZONE" for key, _ in exports)
            assert env["settings"]["promptCacheTtl"] == "1h"
            assert env["settings"]["worktree"] == {"baseRef": "head"}
    elif case in ("matches-launch", "v2-matches-launch"):
        if case == "matches-launch":
            # The settings name HOME's folders, read when codeteam binds; rebind them under the fixture's HOME as the
            # seat-files process does.
            constants = load_session_module("launch/_constants", runtime_codeteam)
            monkeypatch.setattr(runtime_codeteam, "AUTO_MODE_ENVIRONMENT", constants.AUTO_MODE_ENVIRONMENT)
            target = runtime_codeteam.launch_target(team, json.loads(team.team_file.read_text()), "runtime")
            expected = runtime_codeteam.write_launch_script(team, "runtime", *target, "test-sid", False).read_text()
        lines = expected.splitlines()
        exports = []
        for line in lines:
            if line.startswith("export "):
                exports.append(shlex.split(line)[1].split("=", 1))
            elif line.startswith("unset "):
                exports.append([shlex.split(line)[1], None])
        command = shlex.split(next(line for line in lines if " --session-id " in line))
        env = seats["runtime"]["restart"]["env"]
        assert env["exports"] == exports
        assert env["settings"] == json.loads(command[command.index("--settings") + 1])
        if case == "v2-matches-launch":
            assert env["flags"] == command[2:command.index("--add-dir")]   # v2's line is `exec <claude> ...`
        else:
            assert env["flags"] == command[1:command.index("--settings")]
            assert env["flags"] == ["--agent", "bilby-mid", "--model", "old-model", "--effort", "low",
                                    "--permission-mode", "acceptEdits", "--setting-sources", "project,local",
                                    "--strict-mcp-config"]
            assert ["PATH", "/opt/homebrew/bin:$HOME/.local/bin:$PATH"] in exports
            assert sum(key == "PATH" for key, _ in exports) == 2
            assert ["JJ_CONFIG", None] in exports
    elif case == "unmapped-entry":
        monkeypatch.setattr(runtime_codeteam, "CLAUDE_ENTRIES", runtime_codeteam.CLAUDE_ENTRIES + ("widgets",))
        with pytest.raises(SystemExit) as error:
            runtime_codeteam.seat_files(team, json.loads(team.team_file.read_text()))
        assert "widgets" in str(error.value)
    elif case == "no-role-file":
        (v55_zone_team.root / "team/roles/runtime.md").unlink()
        assert listing()["seats"]["runtime"]["reread"]["role"] == []
    elif case == "seat-isolation":
        assert seats["Helper"]["reread"]["rules"] == []
        assert seats["Helper"]["reread"]["skills"] == []
        assert seats["Helper"]["restart"]["settings"] == []
        assert seats["Helper"]["restart"]["agents"] == [str(helper / ".claude/agents/private.md")]
        assert str(helper / ".claude/agents/private.md") not in seats["runtime"]["restart"]["agents"]
        assert str(v55_zone_team.zone / ".claude/agents/worker.md") not in seats["Helper"]["restart"]["agents"]
    else:
        def hashes(seat):
            return {kind: [hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in paths]
                    for group in (seat["reread"], seat["restart"])
                    for kind, paths in group.items() if kind != "env"}

        old = hashes(seats["runtime"])
        if case in ("model-change", "effort-change"):
            key, previous, value = ("model", "old-model", "new-model") if case == "model-change" else (
                "effort", "low", "high")
            manifest.write_text(manifest.read_text().replace(f'lane_{key} = "{previous}"',
                                                              f'lane_{key} = "{value}"'))
            after = listing()["seats"]["runtime"]
            assert hashes(after) == old
            env = after["restart"]["env"]
            assert env != seats["runtime"]["restart"]["env"]
            assert env["flags"][env["flags"].index(f"--{key}") + 1] == value
            assert [f"CODETEAM_{key.upper()}", value] in env["exports"]
        else:
            kinds, file = {"rule-change": ({"rules"}, "rules/a.md"),
                           "command-change": ({"commands"}, "commands/c.md"),
                           "agent-change": ({"agents"}, "agents/worker.md"),
                           "hook-change": (set(), "hooks/h.sh")}[case]
            (v55_zone_team.root / "team/claude" / file).write_text("changed\n")
            after = listing()["seats"]["runtime"]
            new = hashes(after)
            assert {key for key in old if old[key] != new[key]} == kinds
            assert after["restart"]["env"] == seats["runtime"]["restart"]["env"]
