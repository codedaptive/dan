from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_approve(team, a):
    """Record the approval of a zone's squash out at the commit its reviewer read (SPEC v5.5 §7.3-7.4). a.change (a
    change ID or a commit) is resolved once, to its change ID, which only the printed lines use, and its current
    commit, whose zone (zone_at_commit) the approval is saved under. With --with-fix FIX, run before Kong folds his fix
    change FIX into the squash: the approval sits at the reviewed commit and records FIX's diff against it
    (_approve_with_fix). Without a commit, re-record the approval at the current commit when rerecord_approval keeps
    it; exit 3 when it changed. Each save runs under the approvals lock (SPEC v5.5 §9); each approval saved tells the
    integration builder (ready_to_builder)."""
    host.require_v55("approve", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"approve {a.change}"):
        change_id, current = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)
        zone = host.zone_at_commit(team, current, cfg, f"approve {a.change}")
        previous = host.approved_commit(team, zone, current)
        if getattr(a, "with_fix", None):
            _approve_with_fix(team, a, change_id, zone, current, previous, cfg)
            return
        if a.commit is None:
            host.rerecord_approval(team, a.change, change_id, zone, current, previous, cfg)
            return
        if a.commit != current:
            host.die(f"approve {a.change}: it is at {current}, not {a.commit}; review it again")
        with host.approvals_lock(team):
            host.save_approval(team, zone, current, "review", previous)
        print(f"approved {change_id} {current}")
        host.ready_to_builder(team, zone, change_id, current)


def _approve_with_fix(team, a, change_id, zone, current, previous, cfg):
    """Approve the zone's squash at a.commit, its current commit, with the fix change a.with_fix sitting on it: record
    "review-fix" with reviewed a.commit and fix the text of fix_diff from a.commit to a.with_fix. Die when a.commit is
    missing or not current, when the fix's parent is not a.commit, or when the fix changes nothing. Saved, the
    integration builder is told it lands once the fix is folded (ready_to_builder)."""
    if a.commit is None:
        host.die(f"approve {a.change}: --with-fix needs the reviewed COMMIT")
    if a.commit != current:
        host.die(f"approve {a.change}: it is at {current}, not {a.commit}; review it again")
    if host.codeteam_jj.resolve_revision(team.repo, f"{a.with_fix}-", config=cfg)[1] != a.commit:
        host.die(f"approve {a.change}: fix {a.with_fix} is not on {a.commit}; make it a change on top of the squash")
    fix = host.codeteam_jj.fix_diff(team.repo, a.commit, a.with_fix, config=cfg)
    if not fix.strip():
        host.die(f"approve {a.change}: {a.with_fix} changes nothing since {a.commit}; approve {a.change} {a.commit}")
    with host.approvals_lock(team):
        host.save_approval(team, zone, a.commit, "review-fix", previous, reviewed=a.commit, fix=fix)
    print(f"approved {change_id} {a.commit} with the fix {a.with_fix}; land-change holds it until the fix is folded")
    host.ready_to_builder(team, zone, change_id, a.commit, f"it lands once the fix {a.with_fix} is folded in")
