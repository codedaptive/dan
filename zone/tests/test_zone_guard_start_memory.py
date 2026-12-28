# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.mode_start import mode_start
from dan.hooks.zone_guard.seat_key import seat_key
from dan.model.decision import Decision
from dan.model.errors import JjError
from dan.model.handoff import Handoff
from dan.model.question_record import QuestionRecord
from dan.model.team_memory_error import TeamMemoryError
from dan.paths.codeteam2 import CODETEAM2
from dan.testing.hooks import FailingMemoryPorts, hook_inputs


class _UnbuiltTeamPorts(SimpleNamespace):
    @property
    def team(self):
        raise SystemExit("bad manifest")


class _UnreadableTeam:
    def session(self, name):
        raise OSError("unreadable")


@pytest.mark.parametrize("env", [{}, {"CODETEAM_SESSION": ""}], ids=["unset", "empty"])
def test_seat_key(env):
    ctx = Session(**hook_inputs(env))
    ctx.ports.team = SimpleNamespace(session=lambda name: SimpleNamespace(key="other"))
    assert seat_key(ctx) == ctx.LANE == ""


@pytest.mark.parametrize("case", [
    "handoff", "unset-bin", "absent", "questions", "questions-no-access", "decisions", "zero", "ordered", "seat", "no-seat", "team-unbuilt", "team-unread",
    "memory-pick", "memory-read", "jj-pick", "jj-read", "os-pick", "os-read",
    "compact-active", "compact-unzoned", "whole-repo", "compact-whole-repo",
])
def test_mode_start_memory(case):
    env = {
        "HOME": "/home/test", "CODETEAM_HOME": "/tools",
        "CODETEAM_BIN": "/opt/dan/v2/bin/codeteam2",
        "CODETEAM_MANIFEST": "/config/example.toml", "CODETEAM_SESSION": "widget",
        "CODETEAM_ZONE": "packages/widget", "CODETEAM_SWT": "/team-x/workcrews/widget/repo",
    }
    if case == "unset-bin":
        del env["CODETEAM_BIN"]
    if case in ("seat", "no-seat", "team-unbuilt", "team-unread"):
        env["CODETEAM_SESSION"] = "Coord-widget"
    if case == "compact-unzoned":
        env["CODETEAM_ZONE"] = ""
    if case in ("whole-repo", "compact-whole-repo"):
        env["CODETEAM_ZONE"] = "."
    inputs = hook_inputs(env, memory_grants=["repo questions read"] if case in ("questions", "ordered") else [])
    files = inputs["ports"].files
    if case in ("seat", "no-seat"):
        inputs["ports"].team = SimpleNamespace(
            session=lambda name: SimpleNamespace(key="widget") if case == "seat" and name == "Coord-widget" else None
        )
    elif case == "team-unbuilt":
        inputs["ports"] = _UnbuiltTeamPorts(**{k: v for k, v in vars(inputs["ports"]).items() if k != "team"})
    elif case == "team-unread":
        inputs["ports"].team = _UnreadableTeam()
    files.ensure_folder("/config")
    files.write_text("/config/example.toml", 'product = "named-team"\n')
    memory = inputs["ports"].team_memory
    if case in ("handoff", "unset-bin", "seat", "ordered", "whole-repo"):
        memory.write_handoff(Handoff("widget", "2026-12-15T12:00:00Z", "private handoff text"))
    if case in ("no-seat", "team-unbuilt", "team-unread"):
        memory.write_handoff(Handoff("Coord-widget", "2026-12-15T12:00:00Z", "private handoff text"))
    if case in ("questions", "questions-no-access", "ordered"):
        memory.ask(QuestionRecord("q1", "2026-12-01", "widget", "first"))
        memory.ask(QuestionRecord("q2", "2026-12-02", "widget", "second"))
    if case in ("decisions", "ordered"):
        memory.decide(Decision("scope", "2026-12-03", "widget", "decided"))
    if case in ("memory-pick", "jj-pick", "os-pick", "memory-read", "jj-read", "os-read"):
        error = {"memory": TeamMemoryError, "jj": JjError, "os": OSError}[case.split("-")[0]]("memory unavailable")
        if case.endswith("pick"):
            ports = {key: value for key, value in vars(inputs["ports"]).items() if key != "team_memory"}
            inputs["ports"] = FailingMemoryPorts(**ports, error=error)
        else:
            def fail_read(*args):
                raise error
            memory.open_questions = fail_read
    ctx = Session(**inputs)
    if case == "whole-repo":
        assert active(ctx) is False
    result = mode_start(ctx, {"source": "compact" if case.startswith("compact") else "startup"})
    text = inputs["stdout"].getvalue()
    handoff = f"{CODETEAM2} handoff /config/example.toml --read" if case == "unset-bin" else "/opt/dan/v2/bin/codeteam2 handoff /config/example.toml --read"
    assert result is None
    assert "reports/handoff.md" not in text
    if case in ("whole-repo", "compact-whole-repo"):
        assert "make zone-test-one" in text
    if case in ("handoff", "unset-bin", "seat", "ordered", "no-seat", "team-unbuilt", "team-unread", "whole-repo"):
        assert "Your handoff (2026-12-15)" in text
        assert handoff in text
    elif case.startswith("compact"):
        assert handoff in text
    elif case.endswith(("pick", "read")):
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
    if case == "questions-no-access":
        assert "Open questions for Bob:" not in text
        assert "codeteam-question" not in text
    if case in ("decisions", "ordered"):
        assert "Team decisions: 1" in text
        assert "/opt/dan/v2/bin/codeteam2 decisions /config/example.toml" in text
    if case == "zero":
        assert "Open questions for Bob:" not in text
        assert "Team decisions:" not in text
    if case == "ordered":
        assert text.index("Your handoff (") < text.index("Open questions for Bob:") < text.index("Team decisions:")
        assert "\n\nOpen questions for Bob:" in text and "\n\nTeam decisions:" in text
