from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_show(team, a):
    """The change's diff, or with --since-approval only what changed since its approved commit (SPEC v5.5 §7.3-7.4)."""
    host.require_v55("show", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"show {a.change}"):
        approved = None
        if a.since_approval:
            approved = host.approved_commit(team, host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)[0])
            if approved is None:
                host.die(f"show {a.change}: no approval recorded")
        host.sys.stdout.write(host.codeteam_jj.show(team.repo, a.change, config=cfg, approved=approved))
