from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_show(team, a):
    """The change's diff, or with --since-approval only what changed since Kong last reviewed it (SPEC v5.5 §7.3-7.4):
    since its approved commit when it has an approval, else since the commit he sent it back at. A send-back removes
    the approval, so an approval that exists is always the newer review."""
    host.require_v55("show", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"show {a.change}"):
        reviewed = None
        if a.since_approval:
            change_id = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)[0]
            reviewed = host.approved_commit(team, change_id) or host.sent_back_commit(team, change_id)
            if reviewed is None:
                host.die(f"show {a.change}: no approval recorded")
        host.sys.stdout.write(host.codeteam_jj.show(team.repo, a.change, config=cfg, approved=reviewed))
