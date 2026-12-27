from dan.hooks.session import Session
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.crew_zone_folder import crew_zone_folder
from dan.hooks.zone_guard.crew_zone_refusal import crew_zone_refusal
from dan.hooks.zone_guard.git_write_paths import git_write_paths
from dan.hooks.zone_guard.holds_zone import holds_zone
from dan.hooks.zone_guard.is_revision import is_revision
from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.lane_refusal import lane_refusal
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.lane_top import lane_top
from dan.hooks.zone_guard.orc_git_paths import orc_git_paths
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.refuses_write import refuses_write

_TREE_WORDS = {"--", ".", ":/"}


def _checkout_paths(ctx: Session, rest: list[str], gcwd: str | None) -> list[str]:
    words = orc_git_paths("checkout", rest)
    top = lane_top(ctx, gcwd)
    return words[1:] if words and top is not None and is_revision(ctx, top, words[0]) else words


def _refuse_path(ctx: Session, what: str, path: str | None, destructive: bool, gcwd: str | None) -> None:
    if path is None:
        if lane_session(ctx):
            deny(f"{what}: the guard cannot tell which folder git runs in, so it cannot judge "
                 "the walls there; run it from a literal folder (cd <folder> && ..., or git -C <folder>)")
        return
    if crew_zone_folder(ctx, path):
        deny(crew_zone_refusal(ctx, what, gcwd))
    if not destructive and not ctx.isfile(path) and holds_zone(ctx, path) and lane_copy(ctx, path):
        return
    if refuses_write(ctx, path):
        deny(lane_refusal(ctx, what, path))


def refuse_lane_git_paths(ctx: Session, sub: str, rest: list[str], gcwd: str | None) -> None:
    if sub not in ("add", "rm", "mv", "restore", "checkout") or (sub in ("restore", "checkout") and orc_only(ctx)):
        return
    writes_tree = sub != "checkout" or not _TREE_WORDS.isdisjoint(rest)
    if writes_tree and gcwd and crew_zone_folder(ctx, ctx.ports.files.realpath(gcwd)):
        deny(crew_zone_refusal(ctx, f"git {sub} in `{gcwd}`", gcwd))
    if sub == "checkout" and "--" not in rest:
        rest = _checkout_paths(ctx, rest, gcwd)
    for word, path, destructive in git_write_paths(ctx, sub, rest, gcwd, workshop=False):
        _refuse_path(ctx, f"git {sub} on `{word}`", path, destructive, gcwd)
