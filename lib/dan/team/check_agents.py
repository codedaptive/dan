"""The missing-agent check (docs/design/SPEC-agent-check-2026-12-02.md): after a start's first turn, the agents
the session has are compared with its agent file's Agent(...) allow-list. The list is replayed from the transcript's
agent listings on top of the list saved for the seat (agents_listed), which is kept and logged whenever it is known.
A resumed start whose transcript lists nothing since the resume keeps the list it last showed: the saved list, or
else the one replayed from the whole transcript. Missing ones get a resume, up to three for one start while
request-lead is missing and one otherwise (agent_check_action), one seat at a time across the machine: each stop
waits for the turn (agent_check_resume), never the start, a seat waiting its turn is not checked again until the turn
is open to it (waits_resume_turn), and each resume's turn is freed once its start has had its check. A first start
whose list has request-lead is never resumed: its lack is logged, reported once (as below) and the start settled.
The resume is withheld, with no /exit, while the session's background work runs or its hold (bg_until) lasts. Still
missing after the last resume, or a resume cancelled by confirm_exit because background work runs in the session
(that ends the start's resumes): the orchestrator gets one NOTE naming the missing types (none when it is the session
missing agents), and Bob one notice, and the session is left as it is."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.seat_harness import seat_harness
from dan.model.errors import FileError, ManifestError, TextError
from dan.model.records import TranscriptRecord
from dan.model.scheduler import READY, START_GRACE_S
from dan.policy.agent_check_action import agent_check_action
from dan.policy.allowed_agents import allowed_agents
from dan.policy.resume_cancelled import resume_cancelled
from dan.team.agent_check_alert import agent_check_alert
from dan.team.agent_check_resume import agent_check_resume
from dan.team.agent_claude_source import agent_claude_source
from dan.team.clear_wake import clear_wake
from dan.team.codex_crew_agents import codex_crew_agents
from dan.team.resume_turn import end_resume_turn, waits_resume_turn
from dan.team.session_agent_file import session_agent_file
from dan.timefmt.epoch import epoch
from dan.transcripts.initial_agents import initial_agents
from dan.transcripts.tail import decoded

if TYPE_CHECKING:
    from dan.ports.files import Files
    from dan.ports.team import AgentCheck

_RESUMES = {1: "One resume", 2: "Two resumes", 3: "Three resumes"}


def _read_records(files, path) -> list[TranscriptRecord]:
    """The transcript's JSON lines; a line that is not a JSON object is skipped."""
    return [row for row in decoded(files.lines(path, errors="replace")) if isinstance(row, dict)]


def _expected(files, path, codex: bool) -> list[str]:
    if path is None:
        return []
    try:
        text = files.read_text(path)
    except OSError:
        return []
    if codex:
        return [n for n in allowed_agents(text) if not agent_claude_source(files, path.parent / f"{n}.md")]
    return [n for n in allowed_agents(text) if files.exists(path.parent / f"{n}.md")]


def _settle(rec: dict) -> None:
    rec.update({"agents_checked": rec["starting_at"], "agents_resumed": None, "agents_resume": False,
                "agents_missing": None, "agents_resumes": None})


def _listed(files, rt, s, rec: dict, now: float, grace_s: float) -> set[str] | None:
    """The agents the seat has, saved as agents_listed and logged; None while not known. Past the grace with no
    listing since the start, a resumed start keeps the list it last showed (the saved list, else the whole
    transcript's); a start with no list at all is settled unchecked."""
    p = rt.transcript(rec)
    records = _read_records(files, p) if p else []
    saved = rec.get("agents_listed")
    listed = initial_agents(records, rec["starting_at"], saved, epoch=epoch)
    if listed is None and now - rec["starting_at"] >= grace_s:
        if rec.get("agents_resumed"):
            listed = set(saved) if saved is not None else initial_agents(records, float("-inf"), epoch=epoch)
        if listed is None:
            # Giving up settles like any outcome: a resume left pending would make every later start a --resume.
            _settle(rec)
            rt.log(f"agent check {s.display}: its transcript listed no agents {int(grace_s)}s after its start; "
                   "not checked")
    if listed is not None:
        rec["agents_listed"] = sorted(listed)
        rt.log(f"agent check {s.display}: has {', '.join(rec['agents_listed'])}")
    return listed


def _check(files, turn, rt, s, st: dict, now: float, grace_s: float) -> None:
    rec = st[s.key]
    path = session_agent_file(rt.team, s)
    try:
        codex = seat_harness(rt.team.data.manifest, s.key) == "codex"
    except ManifestError as e:
        rt.log(f"agent check {s.display}: {type(e).__name__}: {e}")
        _settle(rec)
        return
    if codex and not rt.team.data.manifest.get("claude_source"):
        rec["agents_unchecked"] = rec["starting_at"]
    expected = _expected(files, path, codex)
    if not expected:
        _settle(rec)
        return
    listed = codex_crew_agents(files, rt, s, rec) if codex else _listed(files, rt, s, rec, now, grace_s)
    if listed is None:
        return
    if codex:
        rt.log(f"agent check {s.display}: has {', '.join(sorted(listed))}")
    _act(files, turn, rt, s, st, listed, expected, now)


def _act(files, turn, rt, s, st: dict, listed: set[str], expected: list[str], now: float) -> None:
    rec = st[s.key]
    missing = [n for n in expected if n not in listed]
    action = agent_check_action(rec, missing)
    if action == "ok":
        _settle(rec)
    elif action == "resume" and "request-lead" in listed:
        rt.log(f"agent check {s.display}: missing {', '.join(missing)}; not resumed, it has request-lead")
        agent_check_alert(rt, s, missing, "It was not resumed because it has request-lead")
        _settle(rec)
    elif action == "alert":
        agent_check_alert(rt, s, missing, f"{_RESUMES[rec.get('agents_resumes') or 1]} did not bring them back")
        _settle(rec)
    elif action == "resume" and not rt.needs_observation():
        agent_check_resume(files, turn, rt, s, st, missing, now)


def _due(rec: dict, status: str | None, ready: tuple, held: bool, now: float) -> bool:
    """A ready, unheld session whose start's first turn has shown, that is not yet checked and whose background
    hold (bg_until) has passed."""
    return bool(rec.get("starting_at") and rec.get("first_turn_seen") and status in ready and not held
                and rec.get("agents_checked") != rec["starting_at"] and (rec.get("bg_until") or 0) <= now)


def check_agents(files: Files, turn, rt: AgentCheck, sessions: dict, status: dict, st: dict, now: float, held: set) -> None:
    """Report each running session whose resume confirm_exit cancelled, and check each session that is due. An
    error in one session is logged and the next is checked."""
    for k, s in sessions.items():
        rec = st.get(k) or {}
        try:
            if status.get(k) != "absent" and resume_cancelled(rec, now):
                agent_check_alert(rt, s, rec.get("agents_missing") or [],
                                  "The resume was not made because background work is running in its session")
                upto = rec.get("wake_requested")
                rec.update({"agents_resumed": None, "agents_resume": False, "wake_requested": None,
                            "agents_missing": None, "agents_resumes": None})
                # The disk copy too: save_state's merge would copy the wake on disk back into st.
                if upto:
                    clear_wake(rt.team, k, upto)
            elif _due(rec, status.get(k), READY, k in held, now) and not waits_resume_turn(files, turn, rt.team, k, rec, now):
                resumed = rec.get("agents_resumed")      # read first: settling clears it
                _check(files, turn, rt, s, st, now, START_GRACE_S)
                if resumed and resumed != rec["starting_at"] and rec.get("agents_checked") == rec["starting_at"]:
                    end_resume_turn(files, turn, rt.team, k, resumed)   # the check after the resume frees the turn
        except Exception as e:          # one session's check never stops the others or the loop
            # Files wraps native failures. Keep the session log's original exception name and message.
            if isinstance(e, (FileError, TextError)) and e.__cause__ is not None:
                e = e.__cause__
            elif isinstance(e, FileError):
                e = OSError(e.errno, e.strerror, e.filename)
            rt.log(f"agent check {s.display}: {type(e).__name__}: {e}")
