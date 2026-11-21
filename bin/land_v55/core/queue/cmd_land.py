# cmd_land: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its private helper _exit_on_term follows it: cmd_land is its only caller.

def cmd_land(team, a):
    """Stage 2, with CODETEAM_KINDS_BY_NAME off: a lone work order's units in its own tree; for a set, every member's
    units once on the merged tips. On, no unit test runs for a member with the lead's clean unit record at its own
    tip (D495); a lone work order without one is refused, and a set member without one is unit-tested once on the
    merged tips (D547).
    Merge integration once, check the combined set in its own tree (compile, units, gates) and queue its own tips. The
    integration test steps do not run here: a building set is queued with that step owed, and queue-run runs it at
    landing, once for the batch of every ready entry that owes it, on integration's tip (rule 13, D554).

    All-docs sets skip tests but still check duplicate rulings.
    Test steps whose run intervals' union (waits excluded) is over the limit are flagged on each record and
    reported as a follow-up; the land is queued all the same (R-26, D564).
    The first branch keeps only its own work and integration, not the other members' commits.
    SIGTERM or SIGHUP ends it as an exit (status 143 or 129), so the set's first tree goes back to its branch and
    every member's record is saved as its own (Orc-Moot #4053, D382: a land stopped mid Stage 2 left the first tree
    detached on the set's merge commits; SIGHUP added in D394). A land of a work order that a live land of the same
    team already holds is refused before it reads a record or a tree (Orc-Tessera #4090, D394). A tree that a dead
    land left on its set's merge is put back on its branch before it is read (put_back_set_merge, D401). Every --fixes
    id is checked (check_fix_ids) before Stage 2, any notice or any record is read.
    """
    if v54_unmoved(team):
        die(NOT_MOVED)
    if a.untested:
        die("there is no --untested: the landing tool tests every landing")
    check_fix_ids(team, getattr(a, "fixes", None))
    names = [a.wo, *(a.with_ or [])]
    with term_handlers(_exit_on_term):
        with stage_admit("Stage 2", f"check of {', '.join(names)}", holds=(str(team.manifest), names)):
            check_and_queue(team, a, names)


def _exit_on_term(signum, frame):
    """SIGTERM or SIGHUP as SystemExit, so the finally blocks of a stopped land still run."""
    print(f"land: stopped ({signal.Signals(signum).name}); restoring the trees and records", file=sys.stderr, flush=True)
    sys.exit(128 + signum)
