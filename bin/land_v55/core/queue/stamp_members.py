# stamp_members: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_members(team: Team, a, members: list[tuple[dict, str | None]], names: list[str], zones: list[str],
                  reached: list[str], flag: dict | None, tests_s: float) -> str | bool:
    """Each member's Stage 2 outcome on its record (its reach, the set, this run's R-26 measure of its test steps as
    "stage2_tests_s" (D566), and R-26's slow-tests flag and the no-build label, each dropped when this attempt has
    none), then its queue notices. Returns the set's label (set_label); each member's own no-build label
    (member_label) is set only when the whole set skipped its build."""
    label = set_label(members)
    for rec, kind in members:
        rec.update(zones=zones, reach=reached, set=names, stage2_tests_s=round(tests_s, 1))
        if flag:
            rec["slow_tests"] = flag
        else:
            rec.pop("slow_tests", None)
        if label:
            rec["no_build"] = member_label(rec, kind)
        else:
            rec.pop("no_build", None)
        queue_notices(team, rec, a)
    return label
