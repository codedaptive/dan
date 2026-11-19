from __future__ import annotations

from pathlib import Path

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_fix_folder(team, a):
    """Cut Kong's fix folder on the current commit of the change a.change names (a change ID or a commit ID of it),
    holding the paths of the zone whose squash record holds the change, beside the guard's ledger (else in
    exchange/<guard>), and print it with the removal to run after the fold. The parent folder is made only once the
    change and its zone are found, so a refusal leaves nothing behind. When a.change is neither a prefix of the change
    nor of its current commit, a line says the folder is on the current commit, which Kong reviews again before
    approving."""
    host.require_v55("fix-folder", team)
    cfg = host.jj_config(team)
    what = f"fix-folder {a.change}"
    with host.jj_failures(what):
        change, _ = host.codeteam_jj.current_commit(team.repo, a.change, config=cfg)
        # land-change's lookup: only zones with a folder are asked, since squash_out runs jj in the zone's folder.
        zone = next((z for z in host.v55_zones(team)
                     if (team.root / "zwt" / z).is_dir() and host.zone_squash(team, z, cfg) == change), None)
        if zone is None:
            host.die(f"{what}: no zone's squash record holds {change}")
        ledger = host.guard_ledger(team)
        parent = Path(ledger).parent if ledger else team.root / "exchange" / team.c("kong", team.m.get("guard", "Kong"))
        parent.mkdir(parents=True, exist_ok=True)
        change, commit, folder, name = host.codeteam_jj.fix_folder(team.repo, parent, change,
                                                                  host.zone_folder_paths(team, zone), config=cfg)
    print(f"folder: {folder}")
    print(f"workspace: {name}")
    print(f"commit: {commit}")
    print(f"change: {change}")
    if not change.startswith(a.change) and not commit.startswith(a.change):
        print(f"{a.change} is not the change's current commit; the folder is on {commit}: review it again before "
              "approving")
    print("after the fold, remove the workspace:")
    print(f"jj workspace remove {name}")
