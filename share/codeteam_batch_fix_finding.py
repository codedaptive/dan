"""A failure no batch entry's diff explains becomes a fix finding (rule 13, Bob 2026-11-17; D554, creator #4663).

Rule 13: "A failure in a batch is sent back to the zone that owns the failing code, by file and line; the rest of the
batch stands." When the failing steps' frames match no entry, every entry lands (batch_verdict) and each failing step
goes to the zone that owns it as a fix-forward finding, the way a Stage 5 recheck failure does (open_recheck_finding
in codeteam-land): a step that already has an open test finding gets the batch commit as its "batch_commit" and
nothing new is sent. The batch commit never lands, so it stays out of "Ms": Stage 7 holds a promotion for a finding
whose "Ms" holds an ancestor of the candidate, and a pruned unlanded commit would make that ancestry check refuse
every promotion. A finding opens with "Ms" empty; Stage 5's recheck of the landed work adds a landed M, closes it or
leaves it. Nothing is closed here. Bookkeeping must not
undo a landing that already happened, so an error is logged, never raised.

A step whose tail holds "the check could not run: <why>" failed because its check could not run, not for its code, so
its REQUEST asks for a finding-drop, never a work order. When every failing step refuses with the same cause, they
count as one step, "compile batch (<cause>)", whose finding is for orc: one REQUEST to the orchestrator instead of one
per step per zone, as codeteam-land's recheck counts them (apply_recheck_findings).
"""

from pathlib import Path

from codeteam_callees_incomplete_clause import callees_incomplete_clause
from codeteam_open_test_findings import open_test_findings
from codeteam_step_zone import step_zone

# codeteam-land's tool check prints this, then the reason, as the last line of a check its tool could not run.
_COULD_NOT_RUN = "the check could not run:"


def _refusal_cause(result: dict) -> str | None:
    """The text from the could-not-run marker to the end of the last tail line holding it, stripped; None if none."""
    for line in reversed(result.get("tail") or []):
        if _COULD_NOT_RUN in line:
            return line[line.index(_COULD_NOT_RUN):].strip()
    return None


def _batch_refusals(failing: list[dict]) -> list[dict]:
    """One compile batch step in place of the failing steps when every one shares one refusal cause; otherwise
    failing unchanged. The batch step carries its "cause", which marks it as the batch step: its zone is orc and its
    REQUEST says no code is at fault."""
    causes = {_refusal_cause(result) for result in failing}
    if not failing or None in causes or len(causes) != 1:
        return failing
    cause = causes.pop()
    batch = {"name": f"compile batch ({cause})", "outcome": "FAIL", "cause": cause}
    if "log" in failing[0]:
        batch["log"] = failing[0]["log"]
    return [batch]


def _route(team, result: dict, fid: str) -> str:
    """The REQUEST's ask: a finding-drop for the batch step or a step that refused, since a check that did not
    complete is no verdict on the code; else a work order that fixes the finding."""
    if cause := result.get("cause") or _refusal_cause(result):
        return (f"Its check did not complete ({cause}), so this is no verdict on the code; not real: "
                f"codeteam-land {team.manifest} finding-drop {fid} --reason <why>.")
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
    feature in the step's zone (orc for the batch step); the session and REQUEST text for a new finding, else None.
    The caller holds FindingsLock."""
    name, commit = result["name"], run["commit"]
    existing = next((fix for fix in open_test_findings(land.all_findings(team)) if fix["test"] == name), None)
    if existing:
        feature = existing["id"].rsplit("#", 1)[0]
        listed = land.load_findings(team, feature)
        next(fix for fix in listed if fix["id"] == existing["id"])["batch_commit"] = commit
        land.save_findings(team, feature, listed)
        return None
    # step_zone would read "batch" out of "compile batch (<cause>)" as a zone name.
    zone = "orc" if "cause" in result else step_zone(name, land.is_test_step,
                                                     lambda step: land.step_owner(team, step)) or "orc"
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
            f"{what}. {_route(team, result, fid)}")


def batch_fix_finding(team, land, items: list[tuple[Path, dict]], run: dict) -> None:
    """Record each failing step of run["results"] as a test finding against the landed batch items and send each new
    one to its zone; failing steps that all refuse with one could-not-run cause are one compile batch step, with one
    finding for orc. `land`: codeteam-land's names."""
    wos = [wo for _, entry in items for wo, _ in land.entry_members(entry)]
    try:
        failing = _batch_refusals([result for result in run["results"] if result["outcome"] != "PASS"])
        with land.FindingsLock(team):
            requests = [_record(team, land, items, run, result, wos) for result in failing]
        for request in filter(None, requests):
            team.notify(request[0], "REQUEST", request[1])
    except Exception as ex:
        team.log({"time": land.now(), "wos": wos, "batch_finding_error": f"{type(ex).__name__}: {ex}"})
