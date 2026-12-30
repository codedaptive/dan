# codechi:test rit
"""Runtime Roles/LegacySeats join Loop Team.write_launch_script without starting a seat."""

import json
import re
import shlex
from pathlib import Path

import pytest

from dan.adapters.team import LegacySeats
from dan.model.team import TeamSettings
from dan.ports.team import TeamPorts
from dan.runtime.session import Session
from dan.team.team import Team
from dan.testing.runtime import runtime_ports


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def _backporter_launch(shared_files, tmp_path):
    files = shared_files
    ports = runtime_ports(files)
    ports.env["HOME"] = str(tmp_path / "home")
    files.ensure_folder(Path("/mirror"))
    runtime = Session(ports)
    runtime.AUTO_MODE_ENVIRONMENT = runtime.launch_environment()
    runtime.CLAUDE_BIN = "/never-executed/claude"
    runtime.MCP_FILE = ports.checkout / "mcp.json"
    runtime.ROLES_DIR = ports.checkout / "roles"
    for source in (ROOT / "roles").rglob("*.md"):
        destination = runtime.ROLES_DIR / source.relative_to(ROOT / "roles")
        files.ensure_folder(destination.parent)
        files.write_text(destination, source.read_text())
    manifest = tmp_path / "fixture.toml"
    files.ensure_folder(manifest.parent)
    files.write_text(manifest, (
        'product = "backporter-launch-fixture"\nbase = "develop"\n'
        'repo_name = "fixture"\nmirror_remote = "none"\nlocal_only = true\n'
        'tool_owner = true\nisolate = true\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        '[land]\nenabled = true\nv55 = true\njin = 0\n'
        '[[assistants]]\nname = "Backporter"\nrole = "backporter"\n'
        f'home = {json.dumps(str(tmp_path / "backporter"))}\n'
    ))
    legacy = runtime.Team(str(manifest))
    files.ensure_folder(legacy.team_file.parent)
    files.write_text(legacy.team_file, json.dumps({"lanes": {}}))
    seats = LegacySeats(runtime, legacy)
    loop = Team(str(manifest), TeamSettings("1", tmp_path / "home/.claude.json", {}),
                TeamPorts(files, ports.clock, seats, tmp_path / "tasks", lambda _: None),
                save_push_answer=(None, False, "isolated fixture"))
    loop.render_roles()
    seat = loop.session("Backporter")
    handoff = legacy.ledger("Backporter") / "reports/handoff.md"
    files.ensure_folder(handoff.parent)
    saved = json.dumps({"repository": "fixture/downstream", "run_id": 918273,
                        "state": "in_progress", "completed_run_id": 918272})
    files.write_text(handoff, saved)
    return files, ports, runtime, legacy, loop, seat, handoff, saved


@pytest.mark.parametrize("mode", ["fresh", "seat-resume", "resume", "foreign-transcript"])
def test_runtime_roles_join_loop_backporter_launch(_backporter_launch, tmp_path, mode):
    files, ports, runtime, legacy, loop, seat, handoff, saved = _backporter_launch
    original_role = legacy.home / "roles/Backporter.md"
    rendered = files.read_text(original_role)
    sid = "same-backporter-session"
    local = runtime.transcript_of(str(files.realpath(seat.cwd)), sid)
    if mode == "resume":
        files.ensure_folder(local.parent)
        files.write_text(local, "{\"type\":\"user\"}\n")
    elif mode == "foreign-transcript":
        foreign = runtime.transcript_of(str(tmp_path / "other-seat"), sid)
        files.ensure_folder(foreign.parent)
        files.write_text(foreign, "{\"type\":\"user\"}\n")
    first = "/seat-resume Backporter" if mode == "seat-resume" else None
    mail = "[codeteam] assigned-run fixture/downstream 918273"
    script, launched_sid = loop.write_launch_script(
        seat, resume_sid=sid if mode in ("resume", "foreign-transcript") else None,
        mail=mail, first_prompt=first,
    )
    script_text = files.read_text(script)
    script_artifact = tmp_path / f"backporter-launch-{mode}.sh"
    script_artifact.write_text(script_text)
    commands = script_text.split("\nexec ")[1:]
    assert len(commands) == 1
    try:
        argv = shlex.split(commands[0])
    except ValueError as error:
        pytest.fail(f"Malformed complete exec command in generated launch script {script_artifact}: {error}",
                    pytrace=False)
    assert argv[0] == "/never-executed/claude"
    assert argv.count("--append-system-prompt-file") == 1
    role = Path(argv[argv.index("--append-system-prompt-file") + 1])
    appended = files.read_text(role)
    prompt = argv[-1]
    if mode == "resume":
        assert argv[argv.index("--resume") + 1] == sid == launched_sid
        assert "--session-id" not in argv
        assert role == original_role
        assert prompt.count(mail) == 1
    else:
        assert "--resume" not in argv
        assert argv[argv.index("--session-id") + 1] == str(launched_sid)
        assert launched_sid != sid
        if mode == "seat-resume":
            assert prompt == "/seat-resume Backporter"
            assert role != original_role
            assert appended.startswith(rendered + "\n\n")
            recovery = appended[len(rendered):]
            read_path = re.search(r"earlier handoff is (.+?/handoff\.md)\.", recovery)
            write_path = re.search(r"next handoff to (.+?/handoff\.md)\.", recovery)
            assert read_path and write_path
            assert (read_path.group(1), write_path.group(1)) == (str(handoff), str(handoff))
        else:
            assert role == original_role
            read_path = re.search(r"earlier handoff is (.+?/handoff\.md)\.", prompt)
            write_path = re.search(r"next handoff to (.+?/handoff\.md)\.", prompt)
            assert read_path and write_path
            assert (read_path.group(1), write_path.group(1)) == (str(handoff), str(handoff))
            assert prompt.rindex(str(handoff)) < prompt.index(mail)
            assert prompt.count(mail) == 1
    assert files.read_text(original_role) == rendered
    assert files.read_text(handoff) == saved
    assert not ports.proc.processes
    artifact = {"mode": mode, "argv": argv, "first_prompt": prompt,
                "appended_role_path": str(role), "appended_role": appended,
                "handoff_path": str(handoff), "handoff": json.loads(saved)}
    (tmp_path / f"backporter-startup-{mode}.json").write_text(json.dumps(artifact, indent=2))
