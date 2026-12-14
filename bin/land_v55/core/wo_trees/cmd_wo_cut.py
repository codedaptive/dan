def cmd_wo_cut(team, a):
    """Off [land] v55, a git worktree and branch; on, a ccwuji request folder (§3) whose record keeps the request's
    goal and done (§4 step 1: cut_task, which refuses a cut without them before anything is made; a staff session's
    cut needs neither and keeps those given). Prints the path, its only stdout."""
    staff_as_orc = getattr(a, "staff_as_orc", False)
    if not team.v55:
        wo_cut_git(team, a.zone, a.wo, staff_as_orc)
        return
    partners = getattr(a, "with_", None)
    goal, done, recut = getattr(a, "goal", None), getattr(a, "done", None), False
    if not staff_as_orc:
        goal, done, recut = cut_task(team, a.wo, goal, done)
    try:
        zone, partners = _cut_zone_and_partners(team, a.zone, a.wo, staff_as_orc, recut, partners)
        path = wo_cut_folder(team, zone, a.wo, getattr(a, "paths", None), partners, goal, done)
    except (codeteam_jj.JjError, ValueError) as e:
        die(f"wo-cut {a.wo}: {e}", 3 if (getattr(e, "answer", None) or {}).get("exit") == 3 else 1)
    print(path)


def _cut_zone_and_partners(team, zone, wo, staff_as_orc, recut, partners):
    zone = cut_zone(team, zone, wo, staff_as_orc, recut)
    if partners:
        partners = cut_partners(team, zone, wo, partners)
    return zone, partners
