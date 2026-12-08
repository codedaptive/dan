from __future__ import annotations

from pathlib import Path

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_fix_folder(team, a):
    """Cut Kong's fix folder on the current commit of the change a.change names (a change ID or a commit ID of it),
    holding the paths of the zone whose squash out is at that commit (zone_at_commit), beside the guard's ledger (else in
    exchange/<guard>), and print it with the removal to run after the fold. The parent folder is made only once the
    change, its zone and the zone's paths are found. A refusal before the workspace is added leaves no fix folder; a
    failure after it (a failed sparse set, or the read of the folder's commit) leaves the folder and its workspace;
    and fix_folder can leave a parent folder this made empty. When a.change is neither a
    prefix of the change nor of its current commit, a line says the folder is on the current commit, which Kong
    reviews again before approving. The removal printed is `jj workspace remove <name>`; under history ccwuji it is a
    `ccwuji save` in the folder, then `ccwuji folder remove <folder> --actor codeteam-land`, as ccwuji removes no
    unsaved folder."""
    host.require_v55("fix-folder", team)
    cfg = host.jj_config(team)
    what = f"fix-folder {a.change}"
    with host.jj_failures(what):
        change, current = host.codeteam_jj.current_commit(team.repo, a.change, config=cfg)
        paths = host.zone_folder_paths(team, host.zone_at_commit(team, current, cfg, what))
        ledger = host.guard_ledger(team)
        parent = (Path(host.os.path.expanduser(ledger)).parent if ledger
                  else team.root / "exchange" / team.c("kong", team.m.get("guard", "Kong")))
        parent.mkdir(parents=True, exist_ok=True)
        change, commit, folder, name = host.codeteam_jj.fix_folder(team.repo, parent, change, paths, config=cfg)
    print(f"folder: {folder}")
    print(f"workspace: {name}")
    print(f"commit: {commit}")
    print(f"change: {change}")
    if not change.startswith(a.change) and not commit.startswith(a.change):
        print(f"{a.change} is not the change's current commit; the folder is on {commit}: review it again before "
              "approving")
    if host.codeteam_jj.history() == "ccwuji":
        print("after the fold, save the folder, then remove it:")
        print(f'cd {folder} && ccwuji save "<sentence>"')
        print(f"ccwuji folder remove {folder} --actor {host.codeteam_jj.ACTOR}")
        return
    print("after the fold, remove the workspace:")
    print(f"jj workspace remove {name}")
