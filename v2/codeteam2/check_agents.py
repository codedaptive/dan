"""The missing-agent check: after a start's first turn, the agents its transcript listed are compared with its
agent file's Agent(...) allow-list. Claude Code can start a session without some of the agents its role allows
(a slow start drops them). Missing ones get one resume; still missing after it, the orchestrator gets one NOTE and
Bob one notice, and the session is left as it is."""
import json
from pathlib import Path

from .agent_check_action import agent_check_action
from .allowed_agents import allowed_agents
from .herdr import HerdrError
from .initial_agents import initial_agents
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
    rec.update({"agents_checked": rec["starting_at"], "agents_resumed": None, "agents_resume": False})


def _alert(rt, s, missing: list[str]) -> None:
    text = (f"{s.display} started without agents its role allows: {', '.join(missing)}. One resume did not bring "
            "them back; codeteam leaves it as it is and reports this once.")
    if s.key != "orc":
        rt.store.add("general", "codeteam", "NOTE", rt.team.t.orc_name(), "orc", text)
    try:
        rt.herdr.notify(f"codeteam: {s.display} is missing agents", text)
    except HerdrError as e:
        rt.log(f"agent check {s.display}: notice: {e}")


def _check(rt, s, st: dict, now: float, grace_s: float) -> None:
    rec = st[s.key]
    expected = _expected(rt, s)
    if not expected:
        rec["agents_checked"] = rec["starting_at"]
        return
    p = rt.transcript(rec)
    listed = initial_agents(_read_records(p), rec["starting_at"]) if p else None
    if listed is None:
        if now - rec["starting_at"] >= grace_s:
            rec["agents_checked"] = rec["starting_at"]
            rt.log(f"agent check {s.display}: its transcript listed no agents {int(grace_s)}s after its start; "
                   "not checked")
        return
    missing = [n for n in expected if n not in listed]
    action = agent_check_action(rec, missing)
    if action == "ok":
        _settle(rec)
    elif action == "alert":
        _alert(rt, s, missing)
        _settle(rec)
    elif action == "resume" and not rt._waits() and rt.stop(s, st, "agents") is True:
        # plan starts a lane again once it asked for a wake; start_resumes makes that start a --resume.
        rec.update({"agents_checked": rec["starting_at"], "agents_resumed": rec["starting_at"],
                    "agents_resume": True, "wake_requested": now})
        rt.log(f"agent check {s.display}: missing {', '.join(missing)}; stopped to resume once")


def check_agents(rt, sessions: dict, status: dict, st: dict, now: float, held: set) -> None:
    """Check each ready, unheld session whose start's first turn has shown and that is not yet checked. An error
    in one session is logged and the next is checked."""
    # Read at call time: scheduler imports this module, so a module-level import would be circular.
    from .scheduler import READY, START_GRACE_S
    for k, s in sessions.items():
        rec = st.get(k) or {}
        if not (rec.get("starting_at") and rec.get("first_turn_seen") and status.get(k) in READY
                and k not in held and rec.get("agents_checked") != rec["starting_at"]):
            continue
        try:
            _check(rt, s, st, now, START_GRACE_S)
        except Exception as e:          # one session's check never stops the others or the loop
            rt.log(f"agent check {s.display}: {type(e).__name__}: {e}")
