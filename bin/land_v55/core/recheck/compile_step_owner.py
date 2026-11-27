# compile_step_owner: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def compile_step_owner(team: Team, owner: Callable[[dict], tuple[dict, dict | None]]
                       ) -> Callable[[dict], tuple[dict, dict | None]]:
    """owner, except that a failing "compile <zone> (<folder>)" step (zone_check_steps) is opened against
    fix_forward_owner(team, <folder>), the zone owning the folder it compiled (orc when no zone holds it or two tie
    at the longest entry): the same row and a copy of the landed record with that zone. Any other step, and a step
    whose landed record is None, keeps owner's answer."""
    def routed(test: dict) -> tuple[dict, dict | None]:
        row, rec = owner(test)
        name = test["name"]
        if rec is None or not (name.startswith("compile ") and " (" in name and name.endswith(")")):
            return row, rec
        return row, dict(rec, zone=fix_forward_owner(team, name.split(" (", 1)[1][:-1]))
    return routed
