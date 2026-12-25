from pathlib import Path

from dan.hooks.zone_guard.hand_step_folder import hand_step_folder
from dan.hooks.zone_guard.jin_team import jin_team
from dan.hooks.zone_guard.resolve import resolve


def hand_step_refusal(ctx, p: str, destructive: bool = False) -> str | None:
    if ctx.ORC_ZONE or not jin_team(ctx):
        return None
    folder = hand_step_folder(ctx)
    if folder is None:
        return None
    records = Path(resolve(ctx, folder, ctx.cwd).casefold())
    target = Path(p.casefold())
    if target.is_relative_to(records) or (destructive and records.is_relative_to(target)):
        return f"`{p}` is a rule-2 hand-step record: only the orchestrator writes it; ask the orchestrator with a NOTE"
    return None
