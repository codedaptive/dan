from zone_guard.classify import classify
from zone_guard.lane_copy import lane_copy
from zone_guard.lane_rule import lane_rule
from zone_guard.orc_only import orc_only
from zone_guard.repo_rel import repo_rel


def _orchestrator_owned_path(p):
    """True when p (resolved) is in a lane copy and its repo-relative path is one the manifest's
    orchestrator_owns names. A path outside the lane's copies is never one."""
    rel = repo_rel(p) if lane_copy(p) else None
    return rel is not None and lane_rule().orchestrator_owned(rel)


def refuses_write(p):
    """True when the walls refuse a write to p (resolved) for this lane. check_write still lets a
    generated file (generated_write, SPEC v5.5 §18) and a path the allow list lists for writes (guard_allowed)
    through; check_git's git add, rm and mv go by refuses_write alone and honour neither. An unwalled whole-repo lane
    (orc_only) is refused only an orchestrator_owns path that classify calls "outside", so its
    "own" carve-outs (scratchpad, ledger, .claude, untracked top files, ...) and its "free"
    (outside ~/devlop and ~/dev_docs) hold as for any lane. Any other lane is refused what
    classify calls "outside". The orchestrator (ORC_ZONE) is judged in check_write and
    check_git instead (D587)."""
    if orc_only():
        return _orchestrator_owned_path(p) and classify(p) == "outside"
    return classify(p) == "outside"
