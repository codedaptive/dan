from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_show(team, a):
    """The diff of the commit a.change resolves to, or with --since-approval only what changed since Kong last
    reviewed it (SPEC v5.5 §7.3-7.4, _reviewed). a.change is resolved once; the lines printed name it as given."""
    host.require_v55("show", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"show {a.change}"):
        change_id, commit = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)
        reviewed = _reviewed(team, a.change, change_id, commit, cfg) if a.since_approval else None
        host.sys.stdout.write(host.codeteam_jj.show(team.repo, commit, config=cfg, approved=reviewed))


def _reviewed(team: Team, change: str, change_id: str, commit: str, cfg: Path) -> str:
    """The commit Kong last reviewed: the approved commit of the zone whose squash out is at commit (zone_at_commit),
    or, when no zone's is (a published or withdrawn squash), the commit of an approval record at commit, published
    or not (approval_files); else the commit he sent the change back at. A send-back removes the approval, so an
    approval that exists is always the newer review. Neither: die, "no approval recorded"."""
    zone = host.zone_at_commit(team, commit, cfg, None)
    approved = (host.approved_commit(team, zone, commit) if zone is not None else
                next((r["commit_id"] for _, r in host.approval_files(team) if r.get("commit_id") == commit), None))
    reviewed = approved or host.sent_back_commit(team, change_id)
    if reviewed is None:
        host.die(f"show {change}: no approval recorded")
    return reviewed
