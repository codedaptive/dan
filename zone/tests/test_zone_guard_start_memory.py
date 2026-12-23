# codechi:test zut
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.mode_start import mode_start
from dan.model.decision import Decision
from dan.model.errors import JjError
from dan.model.handoff import Handoff
from dan.model.question_record import QuestionRecord
from dan.model.team_memory_error import TeamMemoryError
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("case", [
    "handoff", "absent", "questions", "decisions", "zero", "ordered", "seat",
    "pick-product", "pick-stem", "pick-unreadable", "memory-pick", "memory-read",
    "jj-pick", "jj-read", "compact-active", "compact-inactive",
])
def test_mode_start_memory(case):
    env = {
        "HOME": "/home/test", "CODETEAM_HOME": "/tools",
        "CODETEAM_MANIFEST": "/config/example.toml", "CODETEAM_SESSION": "widget",
        "CODETEAM_ZONE": "packages/widget", "CODETEAM_SWT": "/team-x/workcrews/widget/repo",
    }
    if case == "seat":
        env["CODETEAM_SESSION"] = "Coord-widget"
    if case == "compact-inactive":
        env["CODETEAM_ZONE"] = "."
    inputs = hook_inputs(env)
    files = inputs["ports"].files
    files.ensure_folder("/team-x/team")
    files.write_text("/team-x/team/team.json", '{"lanes": {"widget": {"path": "packages/widget"}}}')
    if case != "pick-unreadable":
        files.ensure_folder("/config")
        files.write_text("/config/example.toml", 'product = "named-team"\n' if case != "pick-stem" else "")
    pick = inputs["ports"].team_memory
    memory = pick.memory
    if case in ("handoff", "seat", "ordered"):
        memory.write_handoff(Handoff("widget", "2026-12-15", "private handoff text"))
    if case in ("questions", "ordered"):
        memory.ask(QuestionRecord("q1", "2026-12-01", "widget", "first"))
        memory.ask(QuestionRecord("q2", "2026-12-02", "widget", "second"))
    if case in ("decisions", "ordered"):
        memory.decide(Decision("scope", "2026-12-03", "widget", "decided"))
    if case in ("memory-pick", "jj-pick"):
        pick.error = (TeamMemoryError if case == "memory-pick" else JjError)("memory unavailable")
    if case in ("memory-read", "jj-read"):
        error = (TeamMemoryError if case == "memory-read" else JjError)("memory unavailable")
        def fail_read(*args):
            raise error
        memory.open_questions = fail_read
    ctx = Session(**inputs)
    result = mode_start(ctx, {"source": "compact" if case.startswith("compact") else "startup"})
    text = inputs["stdout"].getvalue()
    handoff = "codeteam2 handoff /config/example.toml --read"
    assert result is None
    assert "reports/handoff.md" not in text
    if case in ("handoff", "seat", "ordered"):
        assert "Your handoff (2026-12-15)" in text
        assert handoff in text
    elif case.startswith("compact"):
        assert handoff in text
    elif case.endswith("pick") and case.startswith(("memory", "jj")) or case.endswith("read"):
        assert text.count("Could not read the team's memory (memory unavailable)") == 1
        assert handoff in text
        assert "No handoff yet." not in text
        assert "Open questions for Bob:" not in text
        assert "Team decisions:" not in text
    else:
        assert "No handoff yet." in text
    if case in ("questions", "ordered"):
        assert "Open questions for Bob: 2" in text
        assert "codeteam-question /config/example.toml list" in text
    if case in ("decisions", "ordered"):
        assert "Team decisions: 1" in text
        assert "codeteam2 decisions /config/example.toml" in text
    if case == "zero":
        assert "Open questions for Bob:" not in text
        assert "Team decisions:" not in text
    if case == "ordered":
        assert text.index("Your handoff (") < text.index("Open questions for Bob:") < text.index("Team decisions:")
        assert "\n\nOpen questions for Bob:" in text and "\n\nTeam decisions:" in text
    if case.startswith("pick-") and not case.endswith("unreadable"):
        assert pick.calls == [({} if case == "pick-stem" else {"product": "named-team"},
                               "/config/example.toml", Path("/team-x/team"),
                               "example" if case == "pick-stem" else "named-team", Path("/home/test"))]
    if case == "pick-unreadable":
        assert pick.calls == [({}, "/config/example.toml", Path("/team-x/team"), "example", Path("/home/test"))]
