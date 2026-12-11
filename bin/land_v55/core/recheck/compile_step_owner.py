# compile_step_owner: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def compile_step_owner(team: Team, owner: Callable[[dict], tuple[dict, dict | None]]
                       ) -> Callable[[dict], tuple[dict, dict | None]]:
    """owner, except that a failing compile step gets codeteam_compile_folder_zone.compile_folder_zone's zone: the
    same row and a copy of the landed record with that zone. That zone is fix_forward_owner(team, <folder>) for
    "compile <zone> (<folder>)" (orc when no zone holds the folder or two tie at the longest entry), and orc for the
    compile batch step "compile batch (<cause>)". Any other step, and a step whose landed record is None, keeps
    owner's answer."""
    def routed(test: dict) -> tuple[dict, dict | None]:
        row, rec = owner(test)
        if rec is None:
            return row, rec
        zone = codeteam_compile_folder_zone.compile_folder_zone(
            test["name"], lambda folder: fix_forward_owner(team, folder))
        return (row, rec) if zone is None else (row, dict(rec, zone=zone))
    return routed
