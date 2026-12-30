from dan.hooks.session import Session
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.seat_key import seat_key
from dan.manifest.seat_agents import seat_agents
from dan.model.errors import JjError
from dan.model.seat_questions import seat_questions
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
        questions = memory.open_questions()
        decisions = len(memory.decisions())
    except (TeamMemoryError, JjError, OSError) as error:
        advice = f"; read your handoff with {read}" if include_handoff else ""
        return [f"Could not read the team's memory ({error}){advice}."]
    lines = []
    if include_handoff:
        lines.append(f"Your handoff ({handoff.date}): read it with {read}." if handoff else "No handoff yet.")
    table = manifest_table(ctx)
    seats = seat_agents(table) if table else {}
    if ctx.LANE in seats and _can_read_questions(ctx):
        count = len(seat_questions(questions, ctx.LANE, seats=seats))
        lines.append(f"Open questions for Bob: {count}; list them with `codeteam-question {ctx.manifest} list`.")
    if decisions:
        lines.append(f"Team decisions: {decisions}; read them with `{ctx.CT_BIN} decisions {ctx.manifest}`.")
    return lines
