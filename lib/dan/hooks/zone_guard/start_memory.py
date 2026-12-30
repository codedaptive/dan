from dan.hooks.session import Session
from dan.hooks.zone_guard.seat_key import seat_key
from dan.model.errors import JjError
from dan.model.team_memory_error import TeamMemoryError


def _can_read_questions(ctx: Session) -> bool:
    try:
        return ctx.ports.memory_check("repo", "questions", "read") is None
    except Exception:
        return False


def start_memory(ctx: Session, *, include_handoff: bool = True) -> list[str]:
    read = f"`{ctx.CT_BIN} handoff {ctx.manifest} --read`"
    try:
        memory = ctx.ports.team_memory
        handoff = memory.handoff(seat_key(ctx)) if include_handoff else None
        questions = len(memory.open_questions())
        decisions = len(memory.decisions())
    except (TeamMemoryError, JjError, OSError) as error:
        advice = f"; read your handoff with {read}" if include_handoff else ""
        return [f"Could not read the team's memory ({error}){advice}."]
    lines = []
    if include_handoff:
        lines.append(f"Your handoff ({handoff.date}): read it with {read}." if handoff else "No handoff yet.")
    if questions and _can_read_questions(ctx):
        lines.append(f"Open questions for Bob: {questions}; list them with `codeteam-question {ctx.manifest} list`.")
    if decisions:
        lines.append(f"Team decisions: {decisions}; read them with `{ctx.CT_BIN} decisions {ctx.manifest}`.")
    return lines
