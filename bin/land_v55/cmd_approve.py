from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_approve(team, a):
    """Record the approval of a change at the commit its reviewer read (SPEC v5.5 §7.3-7.4). With --with-fix, the
    commit given is the one Kong reviewed: the approval names the change's current commit and records the reviewed
    commit and the fix folded in since (the interdiff text); refused when there is no fix. Without a commit,
    re-record the approval at the change's current commit when rerecord_approval keeps it; exit 3 when it changed."""
    host.require_v55("approve", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"approve {a.change}"):
        change_id, current = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)
        previous = host.approved_commit(team, change_id)
        if getattr(a, "with_fix", False):
            _approve_with_fix(team, a, change_id, current, previous, cfg)
            return
        if a.commit is None:
            host.rerecord_approval(team, a.change, change_id, current, previous, cfg)
            return
        if a.commit != current:
            host.die(f"approve {a.change}: it is at {current}, not {a.commit}; review it again")
        host.save_approval(team, change_id, current, "review", previous)
        print(f"approved {change_id} {current}")


def _approve_with_fix(team, a, change_id, current, previous, cfg):
    """Approve at current with the fix since the reviewed commit a.commit; die when a.commit is missing or nothing
    changed since it."""
    if a.commit is None:
        host.die(f"approve {a.change}: --with-fix needs the reviewed COMMIT")
    fix = host.codeteam_jj.show(team.repo, change_id, config=cfg, approved=a.commit)
    if not fix.strip():
        host.die(f"approve {a.change}: no fix since {a.commit}; approve {a.change} {current}")
    host.save_approval(team, change_id, current, "review-fix", previous, reviewed=a.commit, fix=fix)
    print(f"approved {change_id} {current} with its fix since {a.commit}")
