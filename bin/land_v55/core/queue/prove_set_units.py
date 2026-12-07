# prove_set_units: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def prove_set_units(team: Team, members: list[tuple[dict, str | None]], files: list[str]) -> None:
    """A set's unit tests on its merged tips, in the first member's tree, once per zone that has no record there.
    Switch off: every building member's zone: halves that build only together (one zone's code, another's
    Cargo.lock) land as a set (tessera #3835; Bob, Q-52). Switch on: only the zones of members that checked_members
    marked `units_on_merge` (no record at their own tip), with the commands their lead would have run (Bob,
    Q-set-units (a), D547); a member with its own record was taken there and is not run again (D495)."""
    first = members[0][0]
    tree = Path(first["tree"])
    by_name = kinds_by_name(getattr(team, "m", {}).get("env", {}))
    zones = dict.fromkeys(rec["zone"] for rec, docs in members
                          if not docs and (not by_name or rec.get("units_on_merge")))
    for zone in zones:
        if current_units(team, tree, zone, files):
            continue
        if not by_name:
            test_units(team, first, zone, files)
        elif not stage2_steps(team, first, unit_record_steps(team, tree, zone, files, "land"), "unit", zone=zone):
            sys.exit(GATE)
