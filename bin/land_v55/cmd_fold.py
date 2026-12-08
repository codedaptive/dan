from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_fold(team, a):
    """Fold the conflicted commits under a clean tip into that tip (SPEC v5.5 §9 step 3, "Conflicts a later commit
    already resolves"): the zone's commits since origin into zone/<zone>'s commit, or with --wo the request's own
    commits into its folder's last commit (fold_commits says how, and its exits 1, 2, 3 and 5). Exit 5 under a history
    other than "jj", with no jj call: a ccwuji join, move or squash makes no conflicted commit. Exit 5 for a zone this
    team does not know, or a request that is not a folder of that zone. Both folds run under the zone's ZIT lock and its
    landing hold, as a move takes them (SPEC v5.5 §9 step 3, "When"). A zone's fold exits 3 while a running landing
    holds the zone's squash, and afterwards the zone folder's @ is put on the new tip unless it is already there or on
    a child of it."""
    host.require_v55("fold", team)
    if (history := host.codeteam_jj.history()) != "jj":
        host.die(f"fold: not available under history {history}: under it a conflicted join, move or squash makes no "
                 "commit, so there is nothing to fold")
    if a.zone not in host.v55_zones(team):
        host.die(f"fold {a.zone}: not a zone of this team")
    cfg = host.jj_config(team)
    if a.wo:
        _fold_request(team, a.zone, a.wo, cfg)
        return
    folder = host.existing_zone_folder(team, "fold", a.zone)
    key = f"zone/{a.zone}"
    origin = team.m.get("base", "main")
    with (host.codeteam_jj.zit_lock(team.repo, key), host.landing_hold_lock(team, a.zone),
          host.jj_failures(f"fold {a.zone}")):
        if a.zone in host.held_zones(team):
            host.die(f"fold {a.zone}: a running landing holds its squash; fold once the landing ends", host.GATE)
        squash = host.codeteam_jj.squash_out(team.repo, folder, origin, key, config=cfg)
        host.fold_commits(folder, a.zone, f"{origin}..{key}", key, cfg, squash)
        if not host.codeteam_jj._log(folder, f"@ & ({key} | children({key}))", "commit_id", cfg, None).strip():
            host.codeteam_jj._jj(["new", key], folder, cfg, None)


def _fold_request(team: Team, zone: str, wo: str, cfg: Path) -> None:
    """Fold a request's own commits: those after its recorded start (zone_boundary, else base) through the folder's
    last commit (@-), less a set member's partner side, the range zone_boundary reads (SPEC v5.5 §4 step 4). It runs
    under the zone's ZIT lock and its landing hold, as the zone's fold does."""
    rec = team.wo(wo)
    if "workspace" not in rec or rec.get("zone") != zone:
        host.die(f"fold {zone} --wo {wo}: {wo} is not a request folder of zone {zone}")
    folder = rec["tree"]
    boundary = rec.get("zone_boundary") or rec["base"]
    with (host.codeteam_jj.zit_lock(team.repo, f"zone/{zone}"), host.landing_hold_lock(team, zone),
          host.jj_failures(f"fold {zone} --wo {wo}")):
        bound = host.partner_bound(folder, rec, cfg) if rec.get("merge_parents", [])[1:] else []
        mine = f"({boundary}..@-)" + (f" ~ ::({'|'.join(bound)})" if bound else "")
        host.fold_commits(folder, wo, mine, "@-", cfg, None)
