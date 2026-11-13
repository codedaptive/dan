from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_squash(team, a):
    """Squash the zone's work since base into one change on base (SPEC v5.5 §7.1), or, while its last squash is still
    out, fold the new work into that squash (settled S-2). Exit 0 clean, 2 conflicted."""
    host.require_v55("squash", team)
    folder = host.existing_zone_folder(team, "squash", a.zone)
    cfg = host.jj_config(team)
    key = f"zone/{a.zone}"
    origin = team.m.get("base", "main")
    # The choice and the act share one hold of the ZIT lock; its flock is not re-entrant, so the library's own
    # squash and rework are told not to take it again (squash_out takes no lock).
    with host.jj_failures(f"squash {a.zone}"), host.codeteam_jj.zit_lock(team.repo, key):
        if host.codeteam_jj.squash_out(team.repo, folder, origin, key, config=cfg):
            verb, made = "rework", host.codeteam_jj.rework(team.repo, folder, origin, key, config=cfg,
                                                      lock=lambda path: host.nullcontext())
        else:
            verb, made = "squash", host.codeteam_jj.squash(team.repo, folder, origin, key, a.message or f"squash {key}",
                                                      config=cfg, lock=lambda path: host.nullcontext())
    print(f"{verb} {made.change_id} {made.commit_id}{' conflicted' if made.conflicted else ''}")
    if made.conflicted:
        host.sys.exit(host.CONFLICT)
