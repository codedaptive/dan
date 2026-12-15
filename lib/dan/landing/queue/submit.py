import signal
import sys

from dan.manifest.landing import jin2
from dan.landing.landing.workspace import Lock
from dan.landing.queue.followups import report_slow_tests
from dan.landing.queue.members import checked_members, stage2_entry, stamp_members
from dan.landing.queue.merge import check_combined_members, merge_checked_base
from dan.landing.queue.timing import is_test_step, slow_tests_flag, step_run_seconds
from dan.landing.reach.paths import changed_files
from dan.landing.review.fixes import check_fix_ids
from dan.landing.review.history import own_base
from dan.landing.review.requests import queue_stage3, stage3_request
from dan.landing.shared.commands import NOT_MOVED, die, now, out
from dan.landing.shared.migration import v54_unmoved
from dan.landing.validation.stages import stage_admit
from dan.ports.landing import LandingPorts
from dan.timefmt.intervals import test_run_s


def cmd_land(team, a, *, ports: LandingPorts):
    """Stage 2, with CODETEAM_KINDS_BY_NAME off: a lone work order's units in its own tree; for a set, every member's
    units once on the merged tips. On, no unit test runs for a member with the lead's clean unit record at its own
    tip (D495); a lone work order without one is refused, and a set member without one is unit-tested once on the
    merged tips (D547).
    Merge integration once, check the combined set in its own tree (compile, units, gates) and queue its own tips. The
    integration test steps do not run here: a building set is queued with that step owed, and queue-run runs it at
    landing, once for the batch of every ready entry that owes it, on integration's tip (rule 13, D554).

    All-docs sets skip tests.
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
    if v54_unmoved(ports, team):
        die(ports, NOT_MOVED)
    if a.untested:
        die(ports, "there is no --untested: the landing tool tests every landing")
    check_fix_ids(ports, team, getattr(a, "fixes", None))
    names = [a.wo, *(a.with_ or [])]
    with ports.term_handlers(_exit_on_term):
        with stage_admit(ports, "Stage 2", f"check of {', '.join(names)}", holds=(str(team.manifest), names)):
            check_and_queue(team, a, names, ports=ports)


def _exit_on_term(signum, frame):
    """SIGTERM or SIGHUP as SystemExit, so the finally blocks of a stopped land still run."""
    print(f"land: stopped ({signal.Signals(signum).name}); restoring the trees and records", file=sys.stderr, flush=True)
    sys.exit(128 + signum)


def check_and_queue(team, a, names: list[str], *, ports: LandingPorts) -> None:
    members = checked_members(team, names, ports=ports)
    try:
        base = out(ports, team.repo, "rev-parse", team.integration)
        merge_checked_base(team, members[0][0], base, members[0][1], test=len(members) == 1, ports=ports)
        for rec, _ in members:
            rec.update(base=base, tip=out(ports, rec["tree"], "rev-parse", "HEAD"), files=changed_files(ports, rec["tree"], own_base(team, rec["tree"], ports=ports)))
        zones, reached = check_combined_members(team, members, base, ports=ports)
        rows = [] if jin2(team.m) else members[0][0].get("stage2") or []
        flag = slow_tests_flag(rows)
        queued = now(ports)
        label = stamp_members(team, a, members, names, zones, reached, flag,
                              test_run_s(rows, is_test_step, step_run_seconds), ports=ports)
    finally:
        for rec, _ in members:
            team.save_wo(rec)
    first = members[0][0]
    files = sum((rec["files"] for rec, _ in members), [])
    note, entry = stage2_entry(team, a.wo, members, base, zones, queued, label, ports=ports)
    with Lock(ports, team):
        requests = queue_stage3(team, [rec for rec, _ in members], entry, queued, ports=ports)
    for reviewer, items in requests.items():
        team.notify(reviewer, "REQUEST", stage3_request(team, items, ports=ports))
    # The follow-up's zone needs the work order's own zone and the files the set changed (D548).
    report_slow_tests(team, flag, ", ".join(names), "Stage 2",
                      {"wo": a.wo, "zone": first["zone"], "stage": 2, "commit": first["tip"]}, files, ports=ports)
    print(f"queued {', '.join(names)}; reach: {', '.join(reached)}; Stage 2 passed{note}; review: {entry['review']}")
