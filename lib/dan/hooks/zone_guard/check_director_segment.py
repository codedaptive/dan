from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.zone_guard.director_command import director_command
from dan.hooks.zone_guard.director_refusal import DIRECTOR_REFUSAL
from dan.hooks.zone_guard.seat_agent import seat_agent
from dan.model.errors import Denied


def check_director_segment(ctx, redirs: list[str], prefix: list[str], words: list[str], cwd: str | None) -> None:
    if seat_agent(ctx) != "director":
        return
    if redirs or prefix or (words and not director_command(ctx, words, cwd or ctx.cwd)):
        raise Denied(PKG_ROUTE + DIRECTOR_REFUSAL.format(name="Bash"))
