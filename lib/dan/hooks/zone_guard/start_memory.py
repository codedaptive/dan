from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.seat_key import seat_key
from dan.model.errors import JjError
from dan.model.team_memory_error import TeamMemoryError


def start_memory(ctx: Session) -> list[str]:
    manifest = ctx.TEAM
    read = f"`codeteam2 handoff {ctx.manifest} --read`"
    try:
        memory = ctx.ports.team_memory(
            manifest, ctx.manifest, ctx.TEAM_ROOT / "team",
            manifest.get("product") or Path(ctx.manifest).stem, ctx.HOME,
        )
        handoff = memory.handoff(seat_key(ctx))
        questions = len(memory.open_questions())
        decisions = len(memory.decisions())
    except (TeamMemoryError, JjError, OSError) as error:
        return [f"Could not read the team's memory ({error}); read your handoff with {read}."]
    lines = [f"Your handoff ({handoff.date}): read it with {read}." if handoff else "No handoff yet."]
    if questions:
        lines.append(f"Open questions for Bob: {questions}; list them with `codeteam-question {ctx.manifest} list`.")
    if decisions:
        lines.append(f"Team decisions: {decisions}; read them with `codeteam2 decisions {ctx.manifest}`.")
    return lines
