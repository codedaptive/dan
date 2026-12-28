from os.path import basename

from dan.hooks.session import Session
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.refuse_sourced_tilde import refuse_sourced_tilde


def mark_source(ctx: Session, words: list[str]) -> None:
    variable = ("$" in words[0] or "`" in words[0]) and (ctx.ORC_ZONE or designer_seat(ctx))
    if variable or basename(words[0]) in ("source", "."):
        ctx.state.SOURCED = True
        refuse_sourced_tilde(ctx, [])
