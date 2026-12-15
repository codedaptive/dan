from collections.abc import Callable

from dan.landing.owners.paths import fix_forward_owner
from dan.landing.queue.followups import zone_session
from dan.landing.review.findings import (
    FindingsLock,
    all_findings,
    load_findings,
    save_findings,
    update_finding,
)
from dan.landing.review.records import feature_of
from dan.ports.landing import LandingPorts
from dan.review.attribution import BATCH as _BATCH
from dan.review.attribution import batch_name as _batch_name
from dan.review.attribution import compile_folder_zone
from dan.review.attribution import refusal_cause as _refusal_cause
from dan.review.findings import open_test_findings
from dan.review.recheck import add_recheck_commit


def recheck_findings(tests: list[dict], open_fixes: list[dict]) -> dict:
    changes = {"open": [], "add": [], "close": []}
    for test in tests:
        if test["result"] == "skipped":  # proves nothing: no finding opens, grows or closes
            continue
        fixes = [fix["id"] for fix in open_fixes if fix["test"] == test["name"]]
        if test["result"] == "pass":
            changes["close"].extend(fixes)
        elif fixes:
            changes["add"].extend(fixes)
        else:
            changes["open"].append(test["name"])
    return {key: list(dict.fromkeys(values)) for key, values in changes.items()}


def landing_fix_note(team, commit: str) -> str:
    """The FIX-FORWARD line for a test failure at a landing commit. Bob, Q-48 (creator #3848, 2026-11-11): the fix
    work order stays cut from integration and merges the failing landing commit when the cause lives only there.
    A Stage 4 conflict is resolved the same way, by merging landing into the tree (landing_conflict).
    own_base keeps Stage 3 on the fix's own commits after such a merge. Under [land] v55 there is no landing branch:
    the fix is a request in the squash's zone, whose folder already holds the published squash, so no note."""
    if team.v55:
        return ""
    return (f" If the cause is on {team.landing} and not in integration, merge {commit[:10]} into the fix tree "
            f"(Bob, Q-48): Stage 3 reviews only the fix's own commits.")


def open_recheck_finding(team, row: dict, rec: dict, test: dict, when: str, *, ports: LandingPorts) -> None:
    """Create and route one test finding while the caller holds FindingsLock."""
    feature = feature_of(rec)
    items = load_findings(team, feature, ports=ports)
    fid = f"{feature}#{len(items) + 1}"
    wos = [row["wo"], *row["overlapping"]]
    what = (f"{test['name']} {'hangs' if test['result'] == 'hung' else 'fails'} at M {row['M'][:10]} "
            f"after an overlapping landing; overlapping work orders: {', '.join(row['overlapping'])}")
    if test.get("failing"):
        what += f"; failing tests: {', '.join(test['failing'])}"
    if test.get("log"):
        what += f"; log: {test['log']}"
    items.append({"id": fid, "time": when, "by": "recheck", "also": [], "feature": feature, "wos": wos,
                  "zone": rec["zone"], "where": test["name"], "severity": 2, "kind": "test", "what": what,
                  "belongs": "", "state": "open", "fixed_by": None, "closed": None, "reason": None,
                  "test": test["name"], "Ms": [row["M"]]})
    save_findings(team, feature, items, ports=ports)
    # A batch test (it carries "cause") or a step whose tail holds the could-not-run refusal failed because it could
    # not run, so no work order is cut for it (Orc ruling #11841) and the fix-tree note does not apply.
    route = (f"Its check did not complete ({test.get('cause') or _refusal_cause(test)}), so this is no verdict on the "
             f"code; not real: codeteam-land {team.manifest} finding-drop {fid} --reason <why>."
             if "cause" in test or _refusal_cause(test) else
             (f"Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land "
              f"{team.manifest} squash {rec['zone']} --fixes {fid}." if team.v55 else
              f"Route as a work order; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}.")
             + landing_fix_note(team, row["M"]))
    team.notify(zone_session(team, rec["zone"]), "REQUEST",
                f"FIX-FORWARD {fid} | zone {rec['zone']} | test {test['name']} | M {row['M'][:10]} | "
                f"work orders {', '.join(wos)} | {what}. {route}")


def apply_recheck_findings(team, row: dict, owner: Callable[[dict], tuple[dict, dict]], tests: list[dict], when: str, *, ports: LandingPorts) -> None:
    """Open, add to and close test findings from one recheck's tests at row["M"]. owner(test) gives the row and the
    landed record a new finding for that failing test is opened against (recheck_owner; for a failing compile step
    outside a move recheck, compile_step_owner's, with fix_forward_owner's zone for the compiled folder).

    Batch rule: when every failing step's tail holds the same "the check could not run: <why>" refusal, the
    steps failed for one cause outside their zones (a missing tool, say), not for their code. They are counted as one
    failing test, "compile batch (<cause>)", opened against the first failing step's owner but with zone orc, so one
    REQUEST goes to the orchestrator instead of one finding per step per zone. Passing steps still close theirs; a
    skipped step neither fails nor closes anything.
    An open compile batch finding stays open while any failing step of a recheck still refuses with its cause,
    whatever the other steps do; a recheck where no failing step refuses with that cause closes it, even when a
    passing step's output prints the marker."""
    refused = {_batch_name(cause) for test in tests if (cause := _refusal_cause(test))}
    tests, owner = _batch_refusals(tests, owner)
    # The lookup and creation share the findings lock so another writer cannot allocate the same id.
    with FindingsLock(team, ports=ports):
        open_fixes = open_test_findings(all_findings(team, ports=ports))
        batches = {fix["id"] for fix in open_fixes if (fix["test"] or "").startswith(_BATCH)}
        changes = recheck_findings(tests + _batches_passing(open_fixes, refused), open_fixes)
        for name in changes["open"]:
            test = next(test for test in tests if test["name"] == name)
            open_recheck_finding(team, *owner(test), test, when, ports=ports)
        for fid in changes["add"]:
            feature = fid.rsplit("#", 1)[0]
            items = load_findings(team, feature, ports=ports)
            if add_recheck_commit(items, fid, row["M"]):
                save_findings(team, feature, items, ports=ports)
    # update_finding takes its own lock; do not nest it under FindingsLock.
    # Keep the closing M so Stage 7 can check whether a candidate includes the passing recheck.
    for fid in changes["close"]:
        update_finding(team, fid, state="closed", closed=when, fixed_by=None, closed_at=row["M"],
                       reason=f"{'no longer refused' if fid in batches else 'passes'} at M {row['M'][:10]}", ports=ports)


def _batches_passing(open_fixes: list[dict], refused: set[str]) -> list[dict]:
    """A passing row for each open compile batch finding's test that is not in refused, the batch test names of the
    causes this recheck's failing steps still refuse with."""
    return [{"name": fix["test"], "result": "pass"} for fix in open_fixes
            if (fix["test"] or "").startswith(_BATCH) and fix["test"] not in refused]


def _batch_refusals(tests: list[dict], owner: Callable[[dict], tuple[dict, dict]]
                    ) -> tuple[list[dict], Callable[[dict], tuple[dict, dict]]]:
    """The passing and skipped tests plus one compile batch test, and an owner routing it to orc, when every failing
    test shares one refusal cause; otherwise tests and owner unchanged. The batch test carries its "cause", which marks
    it as the batch test and tells open_recheck_finding no code is at fault."""
    failing = [test for test in tests if test["result"] not in ("pass", "skipped")]
    causes = {_refusal_cause(test) for test in failing}
    if not failing or None in causes or len(causes) != 1:
        return tests, owner
    first = failing[0]
    cause = causes.pop()
    batch = {"name": _batch_name(cause), "result": "fail", "cause": cause}
    if "log" in first:
        batch["log"] = first["log"]

    def orc_owner(_test: dict) -> tuple[dict, dict]:
        found_row, rec = owner(first)
        return found_row, dict(rec, zone="orc")
    return [test for test in tests if test["result"] in ("pass", "skipped")] + [batch], orc_owner


def compile_step_owner(team, owner: Callable[[dict], tuple[dict, dict | None]], *, ports: LandingPorts) -> Callable[[dict], tuple[dict, dict | None]]:
    """owner, except that a failing compile step gets compile_folder_zone's zone: the
    same row and a copy of the landed record with that zone. That zone is fix_forward_owner(team, <folder>) for
    "compile <zone> (<folder>)" (orc when no zone holds the folder or two tie at the longest entry), and orc for the
    compile batch step "compile batch (<cause>)". Any other step, and a step whose landed record is None, keeps
    owner's answer."""
    def routed(test: dict) -> tuple[dict, dict | None]:
        row, rec = owner(test)
        if rec is None:
            return row, rec
        zone = compile_folder_zone(
            test["name"], lambda folder: fix_forward_owner(ports, team, folder))
        return (row, rec) if zone is None else (row, dict(rec, zone=zone))
    return routed
