# codechi:test zut
"""Codex agent checks use the team's agent TOMLs."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.team import check_agents as mod
from dan.testing.patrol import patrol_inputs
from test_check_agents import AGENT_TEXT, ALLOWED, FakeRuntime, session


@pytest.mark.parametrize(
    "reviewer, all_markdown, override, note_count, has_source, refusal, preset_mark",
    [
        pytest.param("valid", False, False, 0, True, "", False, id="all_valid"),
        pytest.param("valid", False, False, 0, True, "", True, id="all_valid_clears_mark"),
        pytest.param("absent", False, False, 1, True, "", False, id="reviewer_absent"),
        pytest.param("incomplete", False, True, 1, True, "", False, id="reviewer_missing_instructions"),
        pytest.param("absent", True, True, 1, True, "", False, id="markdown_does_not_count"),
        pytest.param("absent_claude", True, False, 0, True, "", False, id="claude_markdown_without_toml"),
        pytest.param("absent_openai", True, False, 1, True, "", False, id="openai_markdown_without_toml"),
        pytest.param("valid", False, False, 0, False, "", False, id="no_claude_source"),
        pytest.param("valid", False, False, 0, True, "fault", False, id="home_unset"),
        pytest.param("valid", False, False, 0, True, "repeat", False, id="home_unset_repeat"),
    ],
)
def test_check_agents(reviewer, all_markdown, override, note_count, has_source, refusal, preset_mark):
    fixture = (Path(__file__).parent / "fixtures/codex/plugin/codex-home-agents/toy-helper.toml").read_text()
    rt = FakeRuntime()
    rt.team.data.manifest.update({
        "lanes": [{"name": "a", "harness": "codex"}],
        "env": {"CODEX_HOME": "/wrong" if override else "{home}/codex"},
    })
    if refusal:
        rt.team.data.manifest.pop("env")
    if has_source:
        rt.team.data.manifest["claude_source"] = "{home}/claude"
    rt.team.cfg = {"session_env": {"a": {"CODEX_HOME": "{home}/codex"}}} if override else {}
    rt.team.expand = lambda value: str(value).replace("{home}", "/team")
    roles = Path("/team/claude/agents")
    agents = Path("/team/codex/agents")
    ports = patrol_inputs(roles, agents, Path("/home/user"))
    files = ports.files
    rt.team.ports = SimpleNamespace(clock=ports.clock, seats=SimpleNamespace(
        launch_target=lambda team, key: SimpleNamespace(cwd=Path("/w/a"), agent="zone-coordinator"),
        data=rt.team.data,
    ))
    rt.team.team_json = lambda: {}
    rt.transcripts = {}
    files.write_text(roles / "zone-coordinator.md", AGENT_TEXT)
    for agent in ALLOWED:
        if all_markdown:
            model = {"absent_claude": "claude-sonnet-4-5", "absent_openai": "gpt-5.4"}.get(reviewer)
            frontmatter_model = f"model: {model}\n" if agent == "change-reviewer" and model else ""
            files.write_text(roles / f"{agent}.md", f"---\nname: {agent}\ndescription: Crew agent\n{frontmatter_model}---\nWork.\n")
        if agent == "change-reviewer" and reviewer.startswith("absent"):
            continue
        text = fixture.replace('name = "toy_helper"', f'name = "{agent}"')
        if agent == "change-reviewer" and reviewer == "incomplete":
            text = "".join(line for line in text.splitlines(keepends=True)
                           if not line.startswith("developer_instructions ="))
        files.write_text(agents / f"{agent}.toml", text)
    st = {"a": {"sid": "sid-a", "starting_at": 1000, "first_turn_seen": True}}
    if preset_mark:
        st["a"]["codex_home_refused"] = "codex-home-refused"
    mod.check_agents(files, Path("/turn"), rt, {"a": session("a")}, {"a": "idle"}, st, 1060, set())
    if refusal:
        if refusal == "repeat":
            mod.check_agents(files, Path("/turn"), rt, {"a": session("a")}, {"a": "idle"}, st, 1060, set())
        assert not any(line.startswith("agent check") for line in rt.logs)
        assert rt.notes == []
        assert rt.stops == []
        assert "agents_checked" not in st["a"]
        log = fault_log_path(files.expanduser("~"))
        lines = files.read_text(log).splitlines() if files.exists(log) else []
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None
        assert (fault.reason, fault.tool, fault.folder) == ("codex-home-refused", "codeteam2", "/w/a")
        assert st["a"].get("codex_home_refused") == "codex-home-unset"
        return
    if preset_mark:
        assert "codex_home_refused" not in st["a"]
    if has_source:
        assert (
            "agent check Coord-a: has change-reviewer, request-lead, test-runner"
            if not note_count and reviewer != "absent_claude"
            else "agent check Coord-a: has request-lead, test-runner"
        ) in rt.logs
        assert "agents_unchecked" not in st["a"]
    else:
        assert st["a"].get("agents_unchecked") == 1000
    assert st["a"].get("agents_checked") == 1000
    assert rt.stops == []
    assert len(rt.notes) == note_count
    if note_count:
        assert rt.notes[0][2] == "NOTE"
        assert "change-reviewer" in rt.notes[0][5]
