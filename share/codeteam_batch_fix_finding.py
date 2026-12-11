"""A failure no batch entry's diff explains becomes a fix finding (rule 13, Bob 2026-11-17; D554, creator #4663).

Rule 13: "A failure in a batch is sent back to the zone that owns the failing code, by file and line; the rest of the
batch stands." When the failing steps' frames match no entry, every entry lands (batch_verdict) and each failing step
goes to the zone that owns it as a fix-forward finding (a "compile <zone> (<folder>)" step to the zone owning its
folder and the compile batch step to orc, as compile_folder_zone says; else step_zone's zone, orc when it has none),
the way a Stage 5 recheck failure does (open_recheck_finding in codeteam-land): a step that already has an open test
finding gets the batch commit as its "batch_commit" and nothing new is sent. The batch commit never lands, so it
stays out of "Ms": Stage 7 holds a promotion for a finding whose "Ms" holds an ancestor of the candidate, and a
pruned unlanded commit would make that ancestry check refuse every promotion. A finding opens with "Ms" empty; Stage
5's recheck of the landed work adds a landed M, closes it or leaves it. Nothing is closed here. Bookkeeping must not
undo a landing that already happened, so an error is logged, never raised.

A step whose tail holds "the check could not run: <why>" failed because its check could not run, not for its code, so
its REQUEST asks for a finding-drop, never a work order. When every failing step refuses with the same cause, they
count as one step, "compile batch (<cause>)", whose finding is for orc: one REQUEST to the orchestrator instead of one
per step per zone, as codeteam-land's recheck counts them (apply_recheck_findings).
"""

from pathlib import Path

from codeteam_batch_name import batch_name
from codeteam_callees_incomplete_clause import callees_incomplete_clause
from codeteam_compile_folder_zone import compile_folder_zone
from codeteam_open_test_findings import open_test_findings
from codeteam_refusal_cause import refusal_cause
from codeteam_step_failed import step_failed
from codeteam_step_zone import step_zone


def _batch_refusals(failing: list[dict]) -> list[dict]:
    """One compile batch step in place of the failing steps when every one shares one refusal cause; otherwise
    failing unchanged. Its name gives it zone orc (compile_folder_zone), and its "cause" makes its REQUEST say it is
    no verdict on the code."""
    causes = {refusal_cause(result) for result in failing}
    if not failing or None in causes or len(causes) != 1:
        return failing
    cause = causes.pop()
    batch = {"name": batch_name(cause), "outcome": "FAIL", "cause": cause}
    if "log" in failing[0]:
        batch["log"] = failing[0]["log"]
    return [batch]


def _route(team, result: dict, fid: str, zone: str) -> str:
    """The REQUEST's ask: a finding-drop for the batch step or a step that refused, since a check that did not
    complete is no verdict on the code; else the fix: on v5.5 a request whose fix goes up in the zone's next squash,
    before v5.5 a work order."""
    if cause := result.get("cause") or refusal_cause(result):
        return (f"Its check did not complete ({cause}), so this is no verdict on the code; not real: "
                f"codeteam-land {team.manifest} finding-drop {fid} --reason <why>.")
    if team.v55:
        return (f"Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land "
                f"{team.manifest} squash {zone} --fixes {fid}.")
    return f"Route as a work order; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}."


def _what(team, result: dict, commit: str) -> str:
    """The finding's text: where the step failed, why the batch landed, its failing tests and log, and which failing
    tests were matched on their stack alone because CodeGraph's callees were incomplete."""
    what = (f"{result['name']} fails in Stage 2's batch run at {commit[:10]} on {team.integration}'s tip; no work "
            "order of the batch changed a file on the failure's path, so they landed")
    if result.get("failing"):
        what += f"; failing tests: {', '.join(result['failing'])}"
    if result.get("log"):
        what += f"; log: {result['log']}"
    if clause := callees_incomplete_clause(result):
        what += f"; {clause}"
    return what


def _record(team, land, items: list[tuple[Path, dict]], run: dict, result: dict,
            wos: list[str]) -> tuple[str, str] | None:
    """Set run["commit"] as the step's open test finding's "batch_commit", or open one on the newest entry's
    feature for the zone owning the step's code (the folder's owner for a compile step, orc for the batch step); the
    session and REQUEST text for a new finding, else None.
    The caller holds FindingsLock."""
    name, commit = result["name"], run["commit"]
    existing = next((fix for fix in open_test_findings(land.all_findings(team)) if fix["test"] == name), None)
    if existing:
        feature = existing["id"].rsplit("#", 1)[0]
        listed = land.load_findings(team, feature)
        next(fix for fix in listed if fix["id"] == existing["id"])["batch_commit"] = commit
        land.save_findings(team, feature, listed)
        return None
    # A compile step goes to the zone owning its folder, as codeteam-land's recheck sends it; compile batch is orc.
    zone = (compile_folder_zone(name, lambda folder: land.fix_forward_owner(team, folder))
            or step_zone(name, land.is_test_step, lambda step: land.step_owner(team, step)) or "orc")
    newest = land.entry_members(items[-1][1])[0][0]
    feature = land.feature_of(land.landed_rec(team, newest) or team.wo(newest))
    findings = land.load_findings(team, feature)
    fid, what = f"{feature}#{len(findings) + 1}", _what(team, result, commit)
    findings.append({"id": fid, "time": land.now(), "by": "queue-run", "also": [], "feature": feature, "wos": wos,
                     "zone": zone, "where": name, "severity": 2, "kind": "test", "what": what, "belongs": "",
                     "state": "open", "fixed_by": None, "closed": None, "reason": None, "test": name,
                     "Ms": [], "batch_commit": commit})
    land.save_findings(team, feature, findings)
    return (land.zone_session(team, zone),
            f"FIX-FORWARD {fid} | zone {zone} | test {name} | M {commit[:10]} | work orders {', '.join(wos)} | "
            f"{what}. {_route(team, result, fid, zone)}")


def batch_fix_finding(team, land, items: list[tuple[Path, dict]], run: dict) -> None:
    """Record each failing step of run["results"] as a test finding against the landed batch items and send each new
    one to its zone; failing steps that all refuse with one could-not-run cause are one compile batch step, with one
    finding for orc. `land`: codeteam-land's names."""
    wos = [wo for _, entry in items for wo, _ in land.entry_members(entry)]
    try:
        failing = _batch_refusals([result for result in run["results"] if step_failed(result["outcome"])])
        with land.FindingsLock(team):
            requests = [_record(team, land, items, run, result, wos) for result in failing]
        for request in filter(None, requests):
            team.notify(request[0], "REQUEST", request[1])
    except Exception as ex:
        team.log({"time": land.now(), "wos": wos, "batch_finding_error": f"{type(ex).__name__}: {ex}"})
