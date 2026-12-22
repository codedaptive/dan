from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.repo_rel import repo_rel
from dan.paths.walls import ORCHESTRATOR, refused_by


def owner_words(ctx, p: str) -> str:
    rel = repo_rel(ctx, p) if lane_copy(ctx, p) else None
    owner = refused_by(rel, lane_rule(ctx)) if rel is not None else None
    if owner is None:
        return "is in another lane's folder"
    if owner == ORCHESTRATOR:
        if lane_rule(ctx).orchestrator_owned(rel):
            return "is owned by the orchestrator (the team manifest's orchestrator_owns names it)"
        return "is owned by the orchestrator (no lane owns it)"
    return f"is in the {owner} lane's folder"
