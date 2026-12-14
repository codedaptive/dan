"""agent_check_resume: stop a seat missing agents for a resume, one seat at a time across the machine
(SPEC-agent-check-2026-12-02 §1.3): up to three resumes for one start while request-lead is missing, one otherwise
(agent_check_action decides)."""
from dan.team.resume_turn import end_resume_turn, take_resume_turn


def agent_check_resume(files, turn, rt, s, st: dict, missing: list[str], now: float) -> None:
    """Stop the seat to resume when it gets the turn (take_resume_turn), count the resume in agents_resumes (1 on
    the first, one more on a resumed start; a resumed start without it has had one), and ask for its wake. A resumed
    start has had its check by now, so its earlier resume's turn is freed first. While another seat has the turn,
    mark it waiting for this start (agents_waiting), log that once, and leave it as it is. A refused stop gives the
    turn back."""
    rec = st[s.key]
    earlier = rec.get("agents_resumed")
    if earlier:
        end_resume_turn(files, turn, rt.team, s.key, earlier)
    if not take_resume_turn(files, turn, rt.team, s.key, rec["starting_at"], now):
        if rec.get("agents_waiting") != rec["starting_at"]:
            rec["agents_waiting"] = rec["starting_at"]
            rt.log(f"agent check {s.display}: missing {', '.join(missing)}; waits its turn to resume")
        return
    if rt.stop(s, st, "agents") is not True:
        end_resume_turn(files, turn, rt.team, s.key, rec["starting_at"])
        return
    resumes = (rec.get("agents_resumes") or 1) + 1 if earlier else 1
    # plan starts a session (staff or lane) again once it asked for a wake; start_resumes makes it a --resume.
    rec.update({"agents_checked": rec["starting_at"], "agents_resumed": rec["starting_at"], "agents_resume": True,
                "wake_requested": now, "agents_missing": missing, "agents_waiting": None, "agents_resumes": resumes})
    rt.log(f"agent check {s.display}: missing {', '.join(missing)}; stopped for resume {resumes}")
