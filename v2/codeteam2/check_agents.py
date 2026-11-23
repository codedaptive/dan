"""The missing-agent check: after a start's first turn, the agents its transcript listed are compared with its
agent file's Agent(...) allow-list. Claude Code can start a session without some of the agents its role allows
(a slow start drops them). Missing ones get one resume. The resume is withheld, with no /exit, while the session's
background work runs or its hold (bg_until) lasts. Still missing after it, or the resume cancelled by confirm_exit
because background work runs in the session: the orchestrator gets one NOTE (none when it is the session missing
agents), and Bob one notice, and the session is left as it is."""
import json
from pathlib import Path

from .agent_check_action import agent_check_action
from .allowed_agents import allowed_agents
from .clear_wake import clear_wake
from .herdr import HerdrError
from .initial_agents import initial_agents
from .resume_cancelled import resume_cancelled
from .session_agent_file import session_agent_file


def _read_text(path: Path) -> str:
    return Path(path).read_text()


def _exists(path: Path) -> bool:
    return Path(path).exists()


def _read_records(path) -> list[dict]:
    """The transcript's JSON lines; a line that is not a JSON object is skipped."""
    records = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict):
                records.append(r)
    return records


def _expected(rt, s) -> list[str]:
    """The allowed agents that have an agent file beside the session's own; [] when it has no readable agent file."""
    path = session_agent_file(rt.team, s)
    if path is None:
        return []
    try:
        text = _read_text(path)
    except OSError:
        return []
    return [n for n in allowed_agents(text) if _exists(path.parent / f"{n}.md")]


def _settle(rec: dict) -> None:
    rec.update({"agents_checked": rec["starting_at"], "agents_resumed": None, "agents_resume": False,
                "agents_missing": None})


def _alert(rt, s, missing: list[str], why: str) -> None:
    text = (f"{s.display} started without agents its role allows: {', '.join(missing)}. {why}; codeteam leaves it "
            "as it is and reports this once.")
    if s.key != "orc":
        rt.store.add("general", "codeteam", "NOTE", rt.team.t.orc_name(), "orc", text)
    try:
        rt.herdr.notify(f"codeteam: {s.display} is missing agents", text)
    except HerdrError as e:
        rt.log(f"agent check {s.display}: notice: {e}")


def _check(rt, s, st: dict, now: float, grace_s: float) -> None:
    rec = st[s.key]
    expected = _expected(rt, s)
    # Giving up settles like any outcome: a resume left pending would make every later start a --resume.
    if not expected:
        _settle(rec)
        return
    p = rt.transcript(rec)
    listed = initial_agents(_read_records(p), rec["starting_at"]) if p else None
    if listed is None:
        if now - rec["starting_at"] >= grace_s:
            _settle(rec)
            rt.log(f"agent check {s.display}: its transcript listed no agents {int(grace_s)}s after its start; "
                   "not checked")
        return
    missing = [n for n in expected if n not in listed]
    action = agent_check_action(rec, missing)
    if action == "ok":
        _settle(rec)
    elif action == "alert":
        _alert(rt, s, missing, "One resume did not bring them back")
        _settle(rec)
    elif action == "resume" and not rt._waits() and rt.stop(s, st, "agents") is True:
        # plan starts a session (staff or lane) again once it asked for a wake; start_resumes makes that start a
        # --resume.
        rec.update({"agents_checked": rec["starting_at"], "agents_resumed": rec["starting_at"],
                    "agents_resume": True, "wake_requested": now, "agents_missing": missing})
        rt.log(f"agent check {s.display}: missing {', '.join(missing)}; stopped to resume once")


def _due(rec: dict, status: str | None, ready: tuple, held: bool, now: float) -> bool:
    """A ready, unheld session whose start's first turn has shown, that is not yet checked and whose background
    hold (bg_until) has passed."""
    return bool(rec.get("starting_at") and rec.get("first_turn_seen") and status in ready and not held
                and rec.get("agents_checked") != rec["starting_at"] and (rec.get("bg_until") or 0) <= now)


def check_agents(rt, sessions: dict, status: dict, st: dict, now: float, held: set) -> None:
    """Report each running session whose resume confirm_exit cancelled, and check each session that is due. An
    error in one session is logged and the next is checked."""
    # Read at call time: scheduler imports this module, so a module-level import would be circular.
    from .scheduler import READY, START_GRACE_S
    for k, s in sessions.items():
        rec = st.get(k) or {}
        try:
            if status.get(k) != "absent" and resume_cancelled(rec, now):
                _alert(rt, s, rec.get("agents_missing") or [],
                       "The resume was not made because background work is running in its session")
                upto = rec.get("wake_requested")
                rec.update({"agents_resumed": None, "agents_resume": False, "wake_requested": None,
                            "agents_missing": None})
                # The disk copy too: save_state's merge would copy the wake on disk back into st.
                if upto:
                    clear_wake(rt.team, k, upto)
            elif _due(rec, status.get(k), READY, k in held, now):
                _check(rt, s, st, now, START_GRACE_S)
        except Exception as e:          # one session's check never stops the others or the loop
            rt.log(f"agent check {s.display}: {type(e).__name__}: {e}")
