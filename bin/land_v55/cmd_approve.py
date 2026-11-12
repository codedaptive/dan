from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_approve(team, a):
    """Record the approval of a change at the commit its reviewer read (SPEC v5.5 §7.3-7.4). Without a commit, re-record
    the approval at the change's current commit when its diff is unchanged since the approved one (settled S-3); exit
    3 when it changed."""
    host.require_v55("approve", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"approve {a.change}"):
        change_id, current = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)
        previous = host.approved_commit(team, change_id)
        if a.commit is None:
            host.rerecord_approval(team, a.change, change_id, current, previous, cfg)
            return
        if a.commit != current:
            host.die(f"approve {a.change}: it is at {current}, not {a.commit}; review it again")
        host.save_approval(team, change_id, current, "review", previous)
        print(f"approved {change_id} {current}")
