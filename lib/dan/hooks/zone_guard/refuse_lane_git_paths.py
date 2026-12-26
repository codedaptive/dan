from dan.hooks.session import Session
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.crew_zone_folder import crew_zone_folder
from dan.hooks.zone_guard.crew_zone_refusal import crew_zone_refusal
from dan.hooks.zone_guard.git_write_paths import git_write_paths
from dan.hooks.zone_guard.holds_zone import holds_zone
from dan.hooks.zone_guard.lane_refusal import lane_refusal
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.refuses_write import refuses_write

_TREE_WORDS = {"--", ".", ":/"}


def refuse_lane_git_paths(ctx: Session, sub: str, rest: list[str], gcwd: str | None) -> None:
    """Refuses a lane's git add, rm, mv, restore or checkout on a path outside its walls. A checkout with no `--`
    may name a branch, so only its words that exist on disk are paths. An unwalled whole-repo lane's restore and
    checkout are not judged."""
    if sub not in ("add", "rm", "mv", "restore", "checkout") or (sub in ("restore", "checkout") and orc_only(ctx)):
        return
    writes_tree = sub != "checkout" or not _TREE_WORDS.isdisjoint(rest)
    if writes_tree and gcwd and crew_zone_folder(ctx, ctx.ports.files.realpath(gcwd)):
        deny(crew_zone_refusal(ctx, f"git {sub} in `{gcwd}`", gcwd))
    may_be_branch = sub == "checkout" and "--" not in rest
    for word, path, _ in git_write_paths(ctx, sub, rest, gcwd, workshop=False):
        if may_be_branch and not (ctx.isfile(path) or ctx.isdir(path)):
            continue
        if crew_zone_folder(ctx, path):
            deny(crew_zone_refusal(ctx, f"git {sub} on `{word}`", gcwd))
        if not ctx.isfile(path) and holds_zone(ctx, path):
            continue
        if refuses_write(ctx, path):
            deny(lane_refusal(ctx, f"git {sub} on `{word}`", path))
