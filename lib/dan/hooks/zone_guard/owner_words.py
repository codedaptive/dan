import os
from pathlib import Path

from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.overlap_words import overlap_words
from dan.hooks.zone_guard.repo_rel import repo_rel
from dan.hooks.zone_guard.tree_top import tree_top
from dan.paths.walls import ORCHESTRATOR, refused_by

_ORCHESTRATOR_OWNS = "is owned by the orchestrator (the team manifest's orchestrator_owns names it)"
_OTHER_LANE = (False, "is in another lane's folder")


def _other_tree(ctx, p: str) -> tuple[bool, str]:
    team = ctx.TEAM_ROOT
    top = tree_top(Path(p), team) if team is not None else None
    if top is None:
        return _OTHER_LANE
    rule = lane_rule(ctx)
    rel = os.path.relpath(p, top)
    if rule.orchestrator_owned(rel):
        return True, _ORCHESTRATOR_OWNS + overlap_words(rule, rel, ORCHESTRATOR)
    lane = top.relative_to(team).parts[1]
    if lane in rule.lanes:
        return False, f"is in the {lane} lane's folder" + overlap_words(rule, rel, lane)
    return _OTHER_LANE


def owner_words(ctx, p: str) -> tuple[bool, str]:
    """Whether the orchestrator owns the path, and the clause naming its owner."""
    if not lane_copy(ctx, p):
        return _other_tree(ctx, p)
    rel = repo_rel(ctx, p)
    if rel is None:
        return _OTHER_LANE
    rule = lane_rule(ctx)
    owner = refused_by(rel, rule)
    if owner is None:
        return _OTHER_LANE
    if owner == ORCHESTRATOR:
        if rule.orchestrator_owned(rel):
            return True, _ORCHESTRATOR_OWNS + overlap_words(rule, rel, owner)
        return True, "is owned by the orchestrator (no lane owns it)"
    return False, f"is in the {owner} lane's folder" + overlap_words(rule, rel, owner)
