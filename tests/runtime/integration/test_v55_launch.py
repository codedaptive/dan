# codechi:test zit
import json
import shlex
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.runtime.roles import Roles


@pytest.mark.parametrize("git,ours,ready", [(True, True, True), (False, True, False), (True, False, False)])
def test_zone_folder_needs_worktree_and_our_hooks(runtime_session, team, shared_files, git, ours, ready, capsys):
    team.m = {"land": {"enabled": True, "v55": True}}
    zone = team.root / "zwt/cli"
    shared_files.ensure_folder(zone / ".claude")
    if git:
        shared_files.write_text(zone / ".git", "gitdir: /repo")
    if ours:
        shared_files.write_text(zone / ".claude/.gitignore", "*\n")
    assert runtime_session.lane_cwd(team, "cli", {}) == (zone if ready else team.root)
    assert runtime_session.lane_ledger_dir(team, "cli", {}) == team.root
    runtime_session.say_zone_fallback(team, "cli", {})
    assert capsys.readouterr().err == ("" if ready else
        f"lane cli: zone folder {zone} is not ready; the session starts in {team.root} instead\n")


@pytest.mark.parametrize("asked,here,had", [(True, True, True), (False, True, True), (True, False, True), (True, False, False)])
def test_resume_requires_local_transcript(runtime_session, tmp_path, shared_files, capsys, asked, here, had):
    if here:
        path = runtime_session.transcript_of(str(tmp_path), "sid")
        shared_files.ensure_folder(path.parent)
        shared_files.write_text(path, "")
    assert runtime_session.resume_here("cli", tmp_path, "sid", asked, had) == (asked and here)
    assert ("starting fresh" in capsys.readouterr().out) == (asked and had and not here)


@pytest.mark.parametrize("mode,canonical,legacy", [
    pytest.param("new", False, False, id="new-seat"),
    pytest.param("resume", True, True, id="ordinary-resume"),
    pytest.param("recover", True, True, id="canonical-wins"),
    pytest.param("recover", True, False, id="canonical-only"),
    pytest.param("recover", False, True, id="legacy-fallback"),
    pytest.param("recover", False, False, id="transcript-only"),
])
def test_write_launch_script_recovery(runtime_session, team, shared_files, mode, canonical, legacy):
    ledger = team.ledger("orc")
    for path, exists in ((ledger / "reports" / "handoff.md", canonical), (ledger / "handoff.md", legacy)):
        if exists:
            shared_files.ensure_folder(path.parent)
            shared_files.write_text(path, "fixture handoff")
    sid = "old-seat-sid" if mode != "recover" else "new-recovery-sid"
    script = runtime_session.write_launch_script(
        team, "orc", team.root, "Orc", "", team.home / "roles" / "orc.md", "", "", sid,
        mode == "resume", recover=mode == "recover",
    )
    argv = shlex.split(next(line for line in shared_files.read_text(script).splitlines()
                            if line.startswith("/bin/claude ")))
    flag = "--resume" if mode == "resume" else "--session-id"
    assert argv[argv.index(flag) + 1] == sid
    assert ("--resume" in argv) == (mode == "resume")
    prompt = argv[-1]
    if mode == "recover":
        assert prompt.index("Cold-start recovery") < prompt.index("codeteam watch orc --now")
        if canonical or legacy:
            selected = ledger / "reports" / "handoff.md" if canonical else ledger / "handoff.md"
            assert str(selected) in prompt
        else:
            assert str(ledger / "reports" / "handoff.md") not in prompt
            assert str(ledger / "handoff.md") not in prompt
        if canonical:
            assert str(ledger / "handoff.md") not in prompt
    elif mode == "new":
        assert "Cold-start recovery" not in prompt
        assert "codeteam watch" not in prompt
    else:
        assert "Cold-start recovery" not in prompt
        assert "codeteam watch orc --now" in prompt


@pytest.mark.parametrize("model,expected", [("", "claude-haiku-5-5"), ("custom", "custom")], ids=["default", "custom"])
def test_launch_target_docs(runtime_session, team, model, expected):
    team.assistants = {"Docs": {"agent": "docs"}}
    team.m = {"land": {"docs_model": model} if model else {}}
    team.assistant_cwd = lambda name: team.root
    team.lane_permission_mode = "auto"
    target = runtime_session.launch_target(team, {}, "Docs")
    assert target == (team.root, "Docs", "docs", team.home / "roles/Docs.md", "auto", expected)


@pytest.mark.parametrize("local", ["absent", "team-link", "repo-file", "other-link"])
def test_seat_files_split_restart_and_reread(runtime_session, shared_files, team, local):
    team.product, team.assistants = "demo", {}
    role = team.home / "roles/orc.md"
    session = runtime_session
    session.launch_target = lambda *args: (team.root, "Orc", "", role, "", "")
    session._env = lambda *args: {"flags": ["--model", "test"]}
    session.ports.walk = lambda path, **kw: shared_files.walk(path) if shared_files.is_dir(path) else []
    claude = team.root / ".claude"
    for path in [role, session.MCP_FILE, *(claude / f"{kind}/one.md" for kind in ("agents", "rules", "hooks")),
                 claude / "rules/.hidden", claude / "settings.json"]:
        shared_files.ensure_folder(path.parent)
        shared_files.write_text(path, "")
    if local == "team-link":
        shared_files.ensure_folder(team.home / "claude")
        shared_files.write_text(team.home / "claude/settings.json", "{}")
        shared_files.symlink(claude / "settings.local.json", team.home / "claude/settings.json")
    elif local == "repo-file":
        shared_files.write_text(claude / "settings.local.json", "{}")
    elif local == "other-link":
        shared_files.write_text(team.root / "other-settings.json", "{}")
        shared_files.symlink(claude / "settings.local.json", team.root / "other-settings.json")
    seat = session.seat_files(team, {"lanes": {}})["seats"]["orc"]
    assert seat["reread"] == {"role": [str(role)], "rules": [str(claude / "rules/one.md")], "commands": [], "skills": []}
    settings = [str(claude / "settings.json")]
    if local == "team-link":
        settings.append(str(claude / "settings.local.json"))
    assert seat["restart"] == {"agents": [str(claude / "agents/one.md")], "settings": settings,
                                "mcp": ["/tools/mcp.json"], "env": {"flags": ["--model", "test"]}}
    with pytest.raises(SystemExit, match="not a seat"):
        session.seat_files(team, {"lanes": {}}, ["missing"])
    session.CLAUDE_ENTRIES += ("widgets",)
    with pytest.raises(SystemExit, match="widgets"):
        session.seat_files(team, {"lanes": {}})


@pytest.mark.parametrize("mode,approver", [("scripted", "the landing tool"), ("kong", "Kong")])
def test_approval_tokens(runtime_session, team, mode, approver):
    team.m = {"land": {"approval": mode, "root_files": ["jin.toml"]},
              "seats": {"reviewer": "Kong", "lander": "Nagatha"}}
    values = runtime_session.approval_role_values(team)
    assert Roles.render("{{approver}}", values) == approver
    if mode == "scripted":
        assert "proven" in values["zone_kong_review"] and "fix-forward" in values["zone_kong_review"]
    team.m["land"]["approval"] = "other"
    with pytest.raises(SystemExit, match="approval"):
        runtime_session.approval_role_values(team)


@pytest.mark.parametrize("case", ["absent", "unknown", "version"])
def test_tool_version(runtime_session, case):
    ports = runtime_session.ports
    ports.find_tool = lambda name: (None if case == "absent" else "/bin/tool", ("PATH", "~/.local/bin"))
    if case == "version":
        ports.proc.programs["/bin/tool"] = lambda r: (0, Result(0, b"tool 1.2.3\nmore\n"))
    assert runtime_session.tool_version("tool") == {
        "version": "tool 1.2.3 (/bin/tool)", "absent": "missing (not on PATH nor in ~/.local/bin)",
        "unknown": "unknown (/bin/tool)"}[case]


@pytest.mark.parametrize("channel,expected", [("general", {"orc","Other"}), ("lane:CLI", {"orc","Other","CLI"}),
                                               ("assistant:Other", {"orc","Other"})],
                         ids=["general", "lane-cli", "assistant-other"])
def test_delivery_deduplicates_and_excludes_sender(runtime_session, team, channel, expected):
    team.inbox = lambda name: name
    team.product, team.assistants, team.orc_name = "demo", {"Other": {}, "Me": {}}, lambda: "Orc-Team"
    runtime_session.drop = Mock()
    runtime_session.deliver(team, {"lanes": {"CLI": {}}}, channel, "Me", "NOTE", "me,Other,other", "text")
    assert {call.args[0] for call in runtime_session.drop.call_args_list} == expected
    assert runtime_session.drop.call_count == len(expected)


@pytest.mark.parametrize("code,stdout,logged", [
    (1, b"", False),
    (0, b"", True),
    (0, b"2026-12-22 01:00 | queued for omega | general Me NOTE orc\n", False),
], ids=["refused", "sent", "queued"])
def test_forward_link_logs_only_after_acceptance(runtime_session, team, tmp_path, shared_files, capsys, code, stdout,
                                                 logged):
    team.assistant_links, team.product = lambda sender: ["peer"], "demo"
    runtime_session._peer_manifest = lambda t, other: "/peer.toml"
    runtime_session.ports.env[env_name("CODETEAM_SESSION")] = "local"
    def say(request):
        assert env_name("CODETEAM_SESSION") not in request.env
        assert request.argv[1:] == ("say", "/peer.toml", "general", "Me", "NOTE", "orc", "[from team demo] text")
        return 0, Result(code, stdout=stdout, stderr=b"refused")
    runtime_session.ports.proc.programs["/tools/v2/bin/codeteam2"] = say
    path = tmp_path / "channel"
    args = SimpleNamespace(channel="link:peer", sender="Me", to="someone")
    if code:
        with pytest.raises(SystemExit, match="refused"):
            runtime_session.forward_link(team, args, "NOTE", "text", path)
    else:
        runtime_session.forward_link(team, args, "NOTE", "text", path)
    assert (shared_files.read_text(path).endswith(" | Me | NOTE someone | text\n") if logged
            else not shared_files.exists(path))
    if stdout:
        assert capsys.readouterr().out == "2026-12-22 01:00 | queued for omega | general Me NOTE orc\n"


def test_seat_environment_prefers_matching_v2_session(runtime_session, team):
    seat = SimpleNamespace(key="cli")
    v2 = SimpleNamespace(session=lambda name: seat, seat_env=Mock(return_value={"flags": ["--v2"]}))
    assert runtime_session._env(team, v2, "cli", "", "", "", "") == {"flags": ["--v2"]}
    v2.seat_env.assert_called_once_with(seat)
    runtime_session.launch_flags = lambda *args: ["--v1"]
    runtime_session.launch_settings = lambda *args: {}
    runtime_session.launch_exports = lambda *args: [("A", "1")]
    assert runtime_session._env(team, v2, "other", "", "", "", "") == {
        "flags": ["--v1"], "settings": {}, "exports": [["A", "1"]]}


def test_manifest_paths_use_the_session_home(runtime_session, tmp_path, shared_files):
    shared_files.write_text(tmp_path / "team.toml", """
product="p"
repo="~/devlop/repo"
repo_name="repo"
worktree_root="~/devlop/team-p"
base="main"
claude_source="~/claude-source"
[[assistants]]
name="helper"
home="~/helper"
[env]
RUSTC_WRAPPER="~/bin/wrapper"
""")
    team = runtime_session.Team("~/team.toml")
    assert team.manifest == tmp_path / "team.toml"
    assert team.repo == tmp_path / "devlop/repo"
    assert team.root == tmp_path / "devlop/team-p"
    assert team.home == team.root / "team"
    assert team.claude_source == tmp_path / "claude-source"
    assert team.assistant_cwd("helper") == tmp_path / "helper"
    assert runtime_session.lane_cwd(team, "cli", {"workdir": "~/lane"}) == tmp_path / "lane"
    assert team.expand(team.env["RUSTC_WRAPPER"]) == str(tmp_path / "bin/wrapper")


@pytest.mark.parametrize("case", ["makes-home", "dry-run", "approved", "outside-import-clears"])
def test_cmd_launch_director_home_and_trust(runtime_session, tmp_path, shared_files, capsys, case):
    shared_files.write_text(tmp_path / "team.toml", '''
product="p"
repo="~/devlop/repo"
repo_name="repo"
worktree_root="~/devlop/team-p"
base="main"
[[assistants]]
name="Director-Q"
agent="director"
home="~/director-home"
''')
    team = runtime_session.Team("~/team.toml")
    home = tmp_path / "director-home"
    cfg = tmp_path / ".claude.json"
    outside = tmp_path / "elsewhere/notes.md"
    runtime_session.ports.env[env_name("CODETEAM_CLAUDE_JSON")] = str(cfg)
    runtime_session.ports.proc.programs["pgrep"] = lambda request: (0, Result(1))
    runtime_session.render_roles = lambda *args: None
    shared_files.ensure_folder(team.team_file.parent)
    shared_files.write_text(team.team_file, json.dumps({"lanes": {}}))
    if case in ("approved", "outside-import-clears"):
        shared_files.ensure_folder(home)
        imported = team.root / "team/claude/rules/global.md" if case == "approved" else outside
        shared_files.write_text(home / "CLAUDE.md", f"@{imported}\n")
    if case == "outside-import-clears":
        shared_files.write_text(cfg, json.dumps({"projects": {str(home): {
            "hasTrustDialogAccepted": True, "hasClaudeMdExternalIncludesApproved": True,
            "hasCompletedProjectOnboarding": True}}}))
    args = SimpleNamespace(targets=["unknown-target"], dry_run=case == "dry-run")
    with pytest.raises(SystemExit, match="unknown target"):
        runtime_session.cmd_launch(team, args)
    output = capsys.readouterr().out
    if case == "dry-run":
        assert "would make" in output
        assert not shared_files.exists(home)
        assert not shared_files.exists(cfg)
    else:
        assert shared_files.is_dir(home)
        if case == "makes-home":
            assert shared_files.is_dir(home / "ledger")
            assert shared_files.is_dir(home / "scratchpad")
        entry = json.loads(shared_files.read_text(cfg))["projects"][str(home)]
        assert entry["hasTrustDialogAccepted"] is True
        if case == "outside-import-clears":
            assert "hasClaudeMdExternalIncludesApproved" not in entry
            assert str(outside) in output
        elif case == "approved":
            assert entry["hasClaudeMdExternalIncludesApproved"] is True
