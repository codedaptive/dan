# codechi:test zut
import re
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
    "mixed-roles", "compact-mixed-roles", "other-role-only", "compact-other-role-only", "unknown-seat",
    "proxy-origin-here", "proxy-origin-away", "invalid-origin-fallback",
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
    if case == "unknown-seat":
        env["CODETEAM_SESSION"] = "visitor"
    inputs = hook_inputs(env, seats=[
        {"key": "widget", "display": "Coord-widget", "home": None},
        {"key": "other", "display": "Coord-other", "home": None},
    ], memory_grants=["repo questions read"] if case in (
        "questions", "ordered", "zero", "mixed-roles", "compact-mixed-roles", "other-role-only",
        "compact-other-role-only", "unknown-seat", "proxy-origin-here", "proxy-origin-away", "invalid-origin-fallback"
    ) else [])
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
    files.write_text("/config/example.toml", 'product = "named-team"\n[[lanes]]\nname = "widget"\n'
                     '[[lanes]]\nname = "other"\n')
    memory = inputs["ports"].team_memory
    if case in ("handoff", "unset-bin", "seat", "ordered", "whole-repo"):
        memory.write_handoff(Handoff("widget", "2026-12-15T12:00:00Z", "private handoff text"))
    if case in ("no-seat", "team-unbuilt", "team-unread"):
        memory.write_handoff(Handoff("Coord-widget", "2026-12-15T12:00:00Z", "private handoff text"))
    if case in ("questions", "questions-no-access", "ordered"):
        memory.ask(QuestionRecord("q1", "2026-12-01", "widget", "first"))
        memory.ask(QuestionRecord("q2", "2026-12-02", "widget", "second"))
    if case in ("mixed-roles", "compact-mixed-roles"):
        memory.ask(QuestionRecord("q1", "2026-12-01", "widget", "own question"))
    if case in ("mixed-roles", "compact-mixed-roles", "other-role-only", "compact-other-role-only"):
        memory.ask(QuestionRecord("q2", "2026-12-02", "other", "other question"))
        memory.ask(QuestionRecord("q3", "2026-12-03", "other", "another question"))
    if case == "unknown-seat":
        memory.ask(QuestionRecord("q1", "2026-12-01", "visitor", "fallback question"))
    if case in ("proxy-origin-here", "proxy-origin-away", "invalid-origin-fallback"):
        who, origin = {
            "proxy-origin-here": ("other", "widget"),
            "proxy-origin-away": ("widget", "other"),
            "invalid-origin-fallback": ("widget", "Coord-other"),
        }[case]
        memory.ask(QuestionRecord("q1", "2026-12-01", who, "proxy question", origin=origin))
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
    if case in ("mixed-roles", "compact-mixed-roles"):
        assert "Open questions for Bob: 1;" in text
        assert "codeteam-question /config/example.toml list" in text
    if case in ("other-role-only", "compact-other-role-only", "zero"):
        assert "Open questions for Bob: 0;" in text
        assert "codeteam-question /config/example.toml list" in text
    if case in ("proxy-origin-here", "proxy-origin-away", "invalid-origin-fallback"):
        expected = {"proxy-origin-here": 1, "proxy-origin-away": 0, "invalid-origin-fallback": 1}[case]
        assert f"Open questions for Bob: {expected};" in text
        assert "codeteam-question /config/example.toml list" in text
    if case == "unknown-seat":
        assert "Open questions for Bob:" not in text
    if case == "questions-no-access":
        assert "Open questions for Bob:" not in text
        assert "codeteam-question" not in text
    if case in ("decisions", "ordered"):
        assert "Team decisions: 1" in text
        assert "/opt/dan/v2/bin/codeteam2 decisions /config/example.toml" in text
    if case == "zero":
        assert "Team decisions:" not in text
    if case == "ordered":
        assert text.index("Your handoff (") < text.index("Open questions for Bob:") < text.index("Team decisions:")
        assert "\n\nOpen questions for Bob:" in text and "\n\nTeam decisions:" in text


@pytest.mark.parametrize("seat,zone,backend,source,question_access,handoff_present", [
    ("orc", None, "files", "compact", True, True),
    ("kong", None, "moot", "compact", True, True),
    ("widget", "packages/widget", "files", "compact", True, True),
    ("widget", "packages/widget", "moot", "compact", True, True),
    ("widget", "packages/widget", "files", "compact", False, True),
    ("widget", "", "files", "compact", True, True),
    ("widget", "", "moot", "compact", True, True),
    ("widget", ".", "files", "compact", True, True),
    ("widget", ".", "moot", "compact", True, True),
    ("widget", "packages/widget", "files", "compact", True, False),
    ("widget", "packages/widget", "files", "startup", True, True),
], ids=["staff-files", "staff-moot", "active-files", "active-moot", "active-questions-denied",
        "inactive-files", "inactive-moot", "whole-repo-files", "whole-repo-moot", "missing-handoff", "startup-control"])
def test_mode_start_cold_start_recovery(seat, zone, backend, source, question_access, handoff_present):
    env = {
        "HOME": "/home/test", "CODETEAM_HOME": "/tools", "CODETEAM_RUNTIME": "herdr",
        "CODETEAM_BIN": "/opt/dan/v2/bin/codeteam2", "CODETEAM_MANIFEST": "/config/example.toml",
        "CODETEAM_SESSION": seat,
    }
    if zone is not None:
        env.update(CODETEAM_ZONE=zone, CODETEAM_SWT="/team-x/workcrews/widget/repo")
    inputs = hook_inputs(env, memory_grants=["repo questions read"] if question_access else [],
                         seats=[{"key": seat, "display": seat, "home": None}])
    files = inputs["ports"].files
    files.ensure_folder("/config")
    files.write_text("/config/example.toml", 'product = "named-team"\ncharter = "/config/charter.md"\n'
                     '[[lanes]]\nname = "widget"\n'
                     f'[memory]\nbackend = "{backend}"\nrepo_url = "http://memory.invalid"\n')
    files.write_text("/config/charter.md", "CHARTER-FIXTURE-TEXT")
    if handoff_present:
        inputs["ports"].team_memory.write_handoff(Handoff(seat, "2026-12-15T12:00:00Z", "private handoff text"))
    inputs["ports"].team_memory.ask(QuestionRecord("q1", "2026-12-01", seat, "first"))
    inputs["ports"].team_memory.decide(Decision("scope", "2026-12-03", seat, "decided"))
    result = mode_start(Session(**inputs), {"source": source, "session_id": "current-session"})
    text = inputs["stdout"].getvalue()
    command = "/opt/dan/v2/bin/codeteam2 handoff /config/example.toml --read"
    assert result is None
    if source == "startup":
        assert "Your handoff (2026-12-15)" in text
        assert f"`{command}`" in text
        assert "Open questions for Bob: 1" in text
        assert "CHARTER-FIXTURE-TEXT" not in text
        assert "transcript" not in text.lower()
        return

    lower = text.lower()
    assert "CHARTER-FIXTURE-TEXT" in text
    assert f"`{command}`" in text
    assert text.index("CHARTER-FIXTURE-TEXT") < text.index(f"`{command}`")
    assert re.findall(r"`([^`]*\bhandoff\b[^`]*)`", text) == [command]
    assert "reports/handoff.md" not in text
    assert "recover-from-compact" not in lower
    if zone in ("packages/widget", "."):
        if question_access:
            assert "Open questions for Bob: 1" in text
            assert "codeteam-question /config/example.toml list" in text
        else:
            assert "Open questions for Bob:" not in text
            assert "codeteam-question /config/example.toml list" not in text
        assert "Team decisions: 1" in text
        assert "/opt/dan/v2/bin/codeteam2 decisions /config/example.toml" in text

    paragraphs = lower.split("\n\n")
    handoff_at = next(i for i, paragraph in enumerate(paragraphs) if command.lower() in paragraph)
    moot_at = next(i for i, paragraph in enumerate(paragraphs) if "journal" in paragraph)
    assert handoff_at < moot_at
    moot = paragraphs[moot_at]
    assert re.search(r"\b(?:only if|when)\b[^.!?]*\bteam\b[^.!?]*\b(?:uses?|using)\b[^.!?]*\bmoot\b", moot)
    assert moot.index("journal") < moot.index("recall")
    assert "memory" in moot
    fallback = paragraphs[moot_at + 1]
    for token in ("missing", "unreadable", "fail", "newest", "authorized", "prior", "local", "source"):
        assert token in fallback
    assert re.search(r"\b(stale|older)\b", fallback)
    assert re.search(r"\b(?:same|current|your own) team\b", fallback)
    assert re.search(r"\b(?:your|own) (?:own )?seat\b", fallback)
    assert re.search(r"\b(?:never|do not|don't)\b[^.!?]*\b(?:another|other) seat(?:'s)? transcript\b", fallback)
    assert re.search(r"\bif your handoff is missing\b[^.!?]*\buse the newest authorized prior local transcript\b"
                     r"[^.!?]*\byour own seat\b[^.!?]*\bsame team\b[^.!?]*\bearlier seat-bound launch record\b"
                     r"[^.!?]*\bfor recall only\b", fallback)
    assert text.lower().index(command.lower()) < text.lower().index("if your handoff is missing")
    assert re.search(r"\bhandoff\b[^.!?]*\b(?:unproven|not proven|cannot be proven|can't be proven|cannot establish|not established)\b|"
                     r"\b(?:unproven|not proven|cannot prove|can't prove|cannot establish)\b[^.!?]*\bhandoff\b", fallback)
    assert re.search(r"\b(?:missing|no) (?:current |same )?team\b|\bteam (?:is |was )?(?:missing|absent)\b", fallback)
    assert re.search(r"\b(?:another|other|different) team\b", fallback)
    reconciliation = paragraphs[moot_at + 2]
    checks = (
        r"\breconcile\b[^.!?]*\bnewer mail and instructions\b[^.!?]*\bcurrent spec\b[^.!?]*\bopen records\b[^.!?]*\bnewest wins\b",
        r"\breport\b[^.!?]*\bwhat changed\b",
        r"\bholds\s*,\s*freezes\s+and\s+pending questions\s+stay in force\b",
        r"\bdo not repeat\b[^.!?]*\bsend\b[^.!?]*\banswer\b[^.!?]*\bfiling\b[^.!?]*\blanding\b[^.!?]*\balready complete\b",
    )
    for check in checks:
        assert re.search(check, reconciliation)
    for index, good, bad in (
        (0, "the newest wins", "newer mail never replaces the recovered instruction"),
        (2, "holds, freezes and pending questions stay in force", "holds are lifted; freezes and pending questions stay in force"),
        (3, "do not repeat a send, answer, filing or landing that is already complete", "repeat the prior sends"),
    ):
        contradictory = reconciliation.replace(good, bad)
        assert contradictory != reconciliation
        for i, check in enumerate(checks):
            assert bool(re.search(check, contradictory)) == (i != index)
    assert not re.search(r"\bhook\b", reconciliation)
    assert re.search(r"\bprior transcript\b[^.!?]*\b(?:not|never)\b[^.!?]*\bproof\b[^.!?]*\b(?:this|current) recovery turn\b[^.!?]*\bcomplet", reconciliation)
