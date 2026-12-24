from __future__ import annotations

import datetime as dt
import json

import dan.landing.checks.timing as checks_timing
import dan.landing.landing.integration as landing_integration
import dan.landing.landing.membership as landing_membership
import dan.landing.moves.publish as moves_publish
import dan.landing.publication.batch as publication_batch
import dan.landing.publication.single as publication_single
from dan.landing.checks.held_failure import held_failure
from dan.landing.folders.guards import jj_failures, require_seat, require_v55
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing.fail_tool_fault import fail_tool_fault
from dan.landing.landing.g7_refused_hold import g7_refused_hold
from dan.landing.landing.require_intact import require_intact
from dan.landing.landing.workspace import Lock
from dan.landing.records.evidence import wuji_published
from dan.landing.shared.commands import CONFLICT, die
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file

_NO_FAILURE = "fail: G7's record names no failure by test; run g7-run, then give the verdict again"


def _check_verdict(ports: LandingPorts, what: str, rec: dict, a, uses_jin: bool) -> None:
    g7_refused_hold(ports, what, rec, uses_jin)
    if a.verdict == "fail":
        if uses_jin and ("g7_tested" in rec or not rec.get("g7_jin_failed")):
            die(ports, f"{what} {_NO_FAILURE}", CONFLICT)
        if not a.failure:
            die(ports, f'{what} fail: give the failures with --failure "<file:line what>"', CONFLICT)
        if uses_jin:
            for failure in a.failure:
                if not held_failure(rec["g7_jin_failed"], failure):
                    die(ports, f"{what} fail: {failure} is not a failure G7's record holds; "
                        "give the failures G7 recorded", CONFLICT)
    elif not uses_jin:
        _check_rerun(ports, what, rec)
        _check_added(ports, what, rec)


def cmd_land_verdict(ports: LandingPorts, team, a):
    """G7: Nagatha's verdict on the waiting landing. fail, when the squash owns a failure (failing_members), puts
    integration back on base, drops the squash's approval and sends the squash back to its zone, else leaves it to
    the base run (fail_landing, off_path_failure); the verdict's placeless failures are owed in OWED_FILE first and
    filed to orc once by the next filing (file_placeless): when the landing, or a batch's rest that lands again
    (reland_rest), publishes, else with the send-back, the hold or the refusal; pass publishes (G8) and runs §9.
    Either verdict first flags G7 tests that ran over the slow-tests limit (g7_slow_tests), which never holds the
    verdict. A Jin team publishes only the tip proved at G7. When Wuji already published the
    landing, only the remaining bookkeeping runs.
    Exit 0 done, 2 a fail without recorded failures or naming a failure Jin did not record, refused
    before anything moves (SPEC v5.5 §11 "A fail that names no failure"), 3 publish refused (base moved, or a member
    sent back, withdrawn or reworked after it landed) or the finish of a published landing refused (above), 5
    refused: either verdict on a non-Jin landing with refused G7 steps until fixed and rerun, or
    a pass on a record marked "g7_check_again" unless g7-run ran its steps and none failed
    ("g7_failed" == []), and a pass on a record marked "added" (land-change --all added squashes to the batch) unless
    a g7-run started at or after the add ran its steps ("g7_started" not before "added", and "g7_failed" saved) or
    the batch has no G7 step; each
    publishes nothing and leaves the record waiting (_check_rerun, _check_added); and a fail whose G7 rerun is a tool
    fault (a step that could not start, does not parse or did not run every requested test), which tells creator,
    assigns and sends back nothing and leaves the landing waiting on its position (fail_tool_fault).

    The change is optional: given, it must be a change that waits, or resolve to the commit one landed; omitted, the
    verdict is on whatever waits. On a batch (SPEC v5.5 §8) the verdict covers every member: the slow-tests flag is
    raised once, naming every member; fail is fail_batch (with no member failing the base run decides,
    off_path_failure, and with one failing the rest wait for a full G7: reland_rest; the rest after a one-out
    send-back, off_path_failure's _one_out, and a backed-out batch landed again on another tree,
    off_path_no_new_failure, wait the same way, with what is owed left for the next filing), pass is publish_batch; a
    pass first reads the review again (unapproved_members):
    a single landing sent back, withdrawn or reworked after it landed is refused with base unmoved, and a batch
    member so found leaves while the rest land again and wait for a full G7 (reland_rest).
    The verdict holds the landing lock; a publish's zone moves run after it is released, before the command returns
    (moves_after_lock). The first move failure is raised after the rest ran: exit 1 for a library, value or OS error
    (move_published_zones), else the error itself; the publish stands.
    Under the landing lock, before anything else, require_seat lets only the integrator's session and a run with no
    session give it; any other is refused, exit 5.
    Right after the record is read, require_intact refuses the verdict, exit 5, naming any members no longer on
    integration. A live G7 keeps the record unchanged. Otherwise the record is removed when none remain, or
    shortened and marked "added" so its G7 steps must run afresh. land-change --all stages the dropped members again."""
    what = "land-verdict" if a.change is None else f"land-verdict {a.change}"
    require_v55(ports, "land-verdict", team)
    with moves_publish.moves_after_lock(ports, team), Lock(ports, team):
        require_seat(ports, team, "land-verdict")
        path = team.dir / LANDING_FILE
        if not is_file(path, ports=ports):
            die(ports, f"{what}: no landing waits for a verdict")
        text = ports.files.read_text(path)
        rec = json.loads(text)
        require_intact(ports, team, what, rec)
        _check_verdict(ports, what, rec, a, jin2(team.m))
        with jj_failures(ports, what):
            if a.change is not None:
                _check_waits(ports, team, what, a.change, rec)
            if a.verdict == "fail" and not jin2(team.m) and not rec.get("g7_failures"):
                die(ports, f"{what} {_NO_FAILURE}", CONFLICT)
            folder = landing_integration.integration_folder(ports, team)
            published = wuji_published(ports, team, rec, what) if a.verdict == "pass" else None
            if published:
                if "batch" in rec:
                    publication_batch.publish_batch(ports, team, rec, folder, published=published)
                else:
                    publication_single.publish_landing(
                        ports, team, rec["change_id"] if a.change is None else a.change, rec, folder, published=published
                    )
                return
            if not jin2(team.m):
                checks_timing.g7_slow_tests(ports, team, folder, rec)
            if a.verdict == "fail":
                fail_tool_fault(ports, team, what, text, rec, folder, a.failure)
            elif "batch" in rec:
                publication_batch.publish_batch(ports, team, rec, folder, g7_passed=True)
            else:
                publication_single.publish_landing(
                    ports, team, rec["change_id"] if a.change is None else a.change, rec, folder, g7_passed=True
                )


def _check_waits(ports: LandingPorts, team: Team, what: str, change: str, rec: dict) -> None:
    """Refuse a named change that is not one of the changes waiting by its change ID, and does not resolve to the
    commit one of them landed."""
    members = landing_membership.landing_members(rec)
    ids = [member["change_id"] for member in members]
    if change in ids or (
        ports.history.resolve_revision(team.repo, change)[1] in {member.get("commit") for member in members}
    ):
        return
    die(ports, f"{what}: {change} is not {'the change' if len(ids) == 1 else 'a change'} waiting ({', '.join(ids)})")


def _check_rerun(ports: LandingPorts, what: str, rec: dict) -> None:
    """Refuse a pass on a record whose failed compile steps wait to run once more (SPEC v5.5 §8 step 3), unless g7-run
    ran them and none failed."""
    if rec.get("g7_check_again") and rec.get("g7_failed") != []:
        die(
            ports,
            f"{what} pass: the failed compile steps wait to run once more; run g7-run, then pass, or give fail "
            'with the failures (--failure "<file:line what>")',
        )


def _check_added(ports: LandingPorts, what: str, rec: dict) -> None:
    """Refuse a pass on a batch that land-change --all added to ("added") until a g7-run started at or after the add
    has run its steps over the whole batch ("g7_failed" saved): no added squash publishes on a G7 that did not test
    it (SPEC v5.5 §8 "Adding to a landed batch"). A batch with no G7 step has nothing to run, and g7-run marks
    nothing for it, so the pass goes on."""
    if "added" not in rec or not rec.get("g7"):
        return
    started = rec.get("g7_started")
    if started and "g7_failed" in rec and dt.datetime.fromisoformat(started) >= dt.datetime.fromisoformat(rec["added"]):
        return
    die(
        ports, f"{what} pass: squashes were added to the batch after its G7; run g7-run over the whole batch, then pass"
    )
