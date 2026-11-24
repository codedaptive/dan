# checked_members: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its two private helpers come first: checked_members is their only caller.

def _refuse_unlandable_set(team: Team, names: list[str]) -> list[dict]:
    """Refuse a landing set that names a work order twice or one already queued, a member that is a jj request
    folder, or an orc set the v5.4 rules refuse; else the members' records, before any is checked or merged. A queued
    work order whose entry's branches moved past their queued tips is told to cancel the entry and land again."""
    if len(set(names)) != len(names):
        die("a work order occurs more than once in the landing set")
    for wo in names:
        if p := entry_path(team, wo):
            moved = lane_entry_moved(team, entry_members(json.loads(p.read_text())), lane_branch_head)
            die(f"{wo} is already queued" + "".join(
                f"; {w}'s branch moved past the queued tip ({tip[:10]} -> {head[:10]}): land-cancel {wo}, then land {wo}"
                for w, head, tip in moved))
    records = [team.wo(wo) for wo in names]
    for rec in records:
        refuse_request_folder(rec, "land checks and queues git work order trees only")
    refusal = v54_orc_refusal(team, names)
    if refusal:
        die(refusal)
    return records


def _prove_units(team: Team, rec: dict, files: list[str], by_name: bool, alone: bool) -> None:
    """A building member's unit proof, unless its tree has a current unit record. Switch on: a lone work order is
    refused, naming the record commands (D495); a set member is marked `units_on_merge`, and its units run once on the
    set's merged tips (Bob, Q-set-units (a), D547: one member's code may need another's, so it can never make a record
    at its own tip). Switch off: its unit tests run in its own tree (a lone work order; a set runs them once on its
    merged tips, Q-52)."""
    if current_units(team, Path(rec["tree"]), rec["zone"], files):
        return
    if by_name and not alone:
        rec["units_on_merge"] = True
        return
    if by_name:
        die(unit_record_refusal(
            rec["wo"], rec["zone"], out(rec["tree"], "rev-parse", "HEAD"),
            unit_step_keys(team, Path(rec["tree"]), rec["zone"], files),
            [cmd for _, cmd in unit_record_steps(team, Path(rec["tree"]), rec["zone"], files, "dev")]))
    test_units(team, rec, files=files)


def checked_members(team: Team, names: list[str]) -> list[tuple[dict, str | None]]:
    """Each member with what it lands as: 'docs-only' or 'comment-only' (no build, no tests: D412), 'test-move' (no
    build; its moved tests run in the integration step or at Stage 6: D576), or None."""
    _refuse_unlandable_set(team, names)
    records = [team.wo(wo) for wo in names]
    for rec in records:
        put_back_set_merge(rec)
    if refusal := carried_check(team, records, open_records, entry_path):
        die(refusal)
    stage2 = []
    for rec in records:
        rec["stage2"] = stage2
        rec.pop("slow_tests", None)     # R-26: a flag describes this attempt's Stage 2 only
        rec.pop("units_on_merge", None)     # D547: so is the mark that its units run on the merged tips
        rec.pop("moved_tests", None)        # D576: and the test moves no_build_kind read in this attempt
    members = []
    # Switch off: a set's unit tests run once, on its merged tips (Bob, 2026-11-11, Q-52). Switch on: no unit test
    # runs for a member that has the lead's clean unit record in its own tree; a lone work order without one is
    # refused (D495), and a set member without one is unit-tested on the merged tips (Bob, Q-set-units (a), D547).
    alone = len(records) == 1
    by_name = kinds_by_name(getattr(team, "m", {}).get("env", {}))
    try:
        for rec in records:
            # files are the member's own, not those it merged from a set partner's tip (Coord-land order
            # set-partner-merge-walls); no files: a Doc-Level declaration only, which tests nothing
            files = check_work_order(team, rec, [r for r in records if r is not rec])
            no_build = no_build_kind(team, rec, files)
            if (by_name or alone) and not no_build:
                _prove_units(team, rec, files, by_name, alone)
            members.append((rec, no_build))
    finally:
        for rec in records:
            team.save_wo(rec)
    return members
