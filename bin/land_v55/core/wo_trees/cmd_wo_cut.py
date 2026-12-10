# cmd_wo_cut: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_wo_cut(team, a):
    """Off [land] v55, a git worktree and branch; on, a ccwuji request folder (§3). Prints the path, its only stdout."""
    staff_as_orc = getattr(a, "staff_as_orc", False)
    if not team.v55:
        wo_cut_git(team, a.zone, a.wo, staff_as_orc)
        return
    zone = cut_zone(team, a.zone, a.wo, staff_as_orc)
    try:
        path = wo_cut_folder(team, zone, a.wo, getattr(a, "paths", None), getattr(a, "with_", None))
    except (codeteam_jj.JjError, ValueError) as e:
        # ccwuji exits 3 when a --with partner's side conflicts with the zone's; its lines name the partner and files.
        die(f"wo-cut {a.wo}: {e}", 3 if (getattr(e, "answer", None) or {}).get("exit") == 3 else 1)
    print(path)
