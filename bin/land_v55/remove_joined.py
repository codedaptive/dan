from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def remove_joined(team: Team, zone: str, cfg: Path) -> None:
    """Remove the zone's joined request folders through remove_request_tree and retire their records once it
    returns. A folder with uncommitted work stays (its root test records are not work, as for join: the removal
    deletes them; for a team that runs ccjin, runs_ccjin, they are work, as for its join), and so does one git cannot
    read as its own work tree (its changes cannot be checked; folder-remove --force removes it, or with no flag
    retires it when gone_workspace names the folder); both keep their records live and the pass goes on. So does
    one remove_request_tree dies on (a guard file it cannot read, or a folder still there after the removal): die
    wrote why, one line names it kept, and the pass goes on, so a zit that passed does not end in an exit. A
    record that vanishes or is torn as it is read is skipped. A JjError or an OSError from the removal prints
    `kept <wo>: <error>`, leaves the folder and its record live, and the pass goes on."""
    ccjin = host.runs_ccjin(team)
    for path in sorted((team.dir / "wo").glob("*.json")):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        # Safe to skip: other zones' zits, joins, folder-remove and wo-retire retire records without this zone's lock,
        # and a join writes its record after it leaves it; a skipped record that is joined stays for the next pass.
        try:
            rec = host.json.loads(path.read_text())
        except (FileNotFoundError, ValueError):
            continue
        if rec.get("zone") != zone or "workspace" not in rec or "joined" not in rec:
            continue
        tree = host.Path(rec["tree"])
        if tree.is_dir() and not host.own_work_tree(tree):
            print(f"kept {rec['wo']}: cannot check for changes in {rec['tree']}; folder-remove {rec['wo']} "
                  f"{'retires it' if host.gone_workspace(team, tree) else '--force removes it'}")
            continue
        if host.uncommitted(rec, except_records=not ccjin):
            print(f"kept {rec['wo']}: uncommitted changes in {rec['tree']}")
            continue
        try:
            host.remove_request_tree(team, rec, cfg)
        except (host.codeteam_jj.JjError, OSError) as e:      # OSError: remove_kept_tree's rmtree
            print(f"kept {rec['wo']}: {e}")
            continue
        except SystemExit:      # die() wrote why to stderr
            print(f"kept {rec['wo']}: {rec['tree']} not removed")
            continue
        host.retire_request(team, rec, "zit")
