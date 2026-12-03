"""agent_check_resume: stop a seat missing agents for its one resume, one seat at a time across the machine
(SPEC-agent-check-2026-12-02 §1.3)."""
from .end_resume_turn import end_resume_turn
from .take_resume_turn import take_resume_turn


def agent_check_resume(rt, s, st: dict, missing: list[str], now: float) -> None:
    """Stop the seat to resume once when it gets the turn (take_resume_turn), and ask for its wake. While another
    seat has the turn, mark it waiting for this start (agents_waiting), log that once, and leave it as it is. A
    refused stop gives the turn back."""
    rec = st[s.key]
    if not take_resume_turn(rt.team, s.key, rec["starting_at"], now):
        if rec.get("agents_waiting") != rec["starting_at"]:
            rec["agents_waiting"] = rec["starting_at"]
            rt.log(f"agent check {s.display}: missing {', '.join(missing)}; waits its turn to resume")
        return
    if rt.stop(s, st, "agents") is not True:
        end_resume_turn(rt.team, s.key, rec["starting_at"])
        return
    # plan starts a session (staff or lane) again once it asked for a wake; start_resumes makes it a --resume.
    rec.update({"agents_checked": rec["starting_at"], "agents_resumed": rec["starting_at"], "agents_resume": True,
                "wake_requested": now, "agents_missing": missing, "agents_waiting": None})
    rt.log(f"agent check {s.display}: missing {', '.join(missing)}; stopped to resume once")
