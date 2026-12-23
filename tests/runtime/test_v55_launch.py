# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.model.process import Result
from dan.runtime.roles import Roles
from dan.runtime.team import Team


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


@pytest.mark.parametrize("model,name", [("", "Docs"), ("custom", "Docs"),
                                         pytest.param("", "zone", id="seat-display-zone")])
def test_launch_target_docs(runtime_session, team, model, name):
    team.assistants = {"Docs": {"agent": "docs"}}
    team.m = {"land": {"docs_model": model, "enabled": True}}
    team.assistant_cwd = lambda name: team.root
    team.lane_permission_mode = "auto"
    team.lane_classes, team.lane_model, team.lane_effort, team.lane_coder = {}, "model", "", "coder"
    team.lane_class_of = Team.lane_class_of.__get__(team)
    team.lane_dir = Team.lane_dir.__get__(team)
    target = runtime_session.launch_target(team, {"lanes": {"zone": {}}}, name)
    if name == "zone":
        assert target[1] == "Coordinator-zone"
    else:
        assert target == (team.root, "Docs", "docs", team.home / "roles/Docs.md", "auto", model or "claude-haiku-4-5")


def test_seat_files_split_restart_and_reread(runtime_session, shared_files, team):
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
    seat = session.seat_files(team, {"lanes": {}})["seats"]["orc"]
    assert seat["reread"] == {"role": [str(role)], "rules": [str(claude / "rules/one.md")], "commands": [], "skills": []}
    assert seat["restart"] == {"agents": [str(claude / "agents/one.md")], "settings": [str(claude / "settings.json")],
                                "mcp": ["/tools/mcp.json"], "env": {"flags": ["--model", "test"]}}
    with pytest.raises(SystemExit, match="not a seat"):
        session.seat_files(team, {"lanes": {}}, ["missing"])
    session.CLAUDE_ENTRIES += ("widgets",)
    with pytest.raises(SystemExit, match="widgets"):
        session.seat_files(team, {"lanes": {}})


@pytest.mark.parametrize("mode,approver", [("scripted", "the landing tool"), ("kong", "Kong")])
def test_approval_tokens(runtime_session, team, mode, approver):
    team.m = {"land": {"approval": mode, "root_files": ["jin.toml"]}}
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
                                               ("assistant:Other", {"orc","Other"})])
def test_delivery_deduplicates_and_excludes_sender(runtime_session, team, channel, expected):
    team.inbox = lambda name: name
    team.product, team.assistants, team.orc_name = "demo", {"Other": {}, "Me": {}}, lambda: "Orc-Team"
    runtime_session.drop = Mock()
    runtime_session.deliver(team, {"lanes": {"CLI": {}}}, channel, "Me", "NOTE", "me,Other,other", "text")
    assert {call.args[0] for call in runtime_session.drop.call_args_list} == expected
    assert runtime_session.drop.call_count == len(expected)


@pytest.mark.parametrize("accepted", [False, True])
def test_forward_link_logs_only_after_acceptance(runtime_session, team, tmp_path, shared_files, accepted):
    team.assistant_links, team.product = lambda sender: ["peer"], "demo"
    runtime_session._peer_manifest = lambda t, other: "/peer.toml"
    runtime_session.ports.env["CODETEAM_SESSION"] = "local"
    def say(request):
        assert "CODETEAM_SESSION" not in request.env
        assert request.argv[1:] == ("say", "/peer.toml", "general", "Me", "NOTE", "orc", "[from team demo] text")
        return 0, Result(int(not accepted), stderr=b"refused")
    runtime_session.ports.proc.programs["/tools/v2/bin/codeteam2"] = say
    path = tmp_path / "channel"
    args = SimpleNamespace(channel="link:peer", sender="Me", to="someone")
    if not accepted:
        with pytest.raises(SystemExit, match="refused"):
            runtime_session.forward_link(team, args, "NOTE", "text", path)
        assert not shared_files.exists(path)
    else:
        runtime_session.forward_link(team, args, "NOTE", "text", path)
        assert shared_files.read_text(path).endswith(" | Me | NOTE someone | text\n")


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
