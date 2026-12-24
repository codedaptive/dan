from pathlib import Path

from dan.failures.integration import callees_incomplete_clause, step_failed, step_refused
from dan.integration.batch_step_zone import batch_step_zone
from dan.review.attribution import batch_name, refusal_cause
from dan.review.findings import open_test_findings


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
    what = (f"{result['name']} fails in the combined integration tests' batch run at {commit[:10]} on "
            f"{team.integration}'s tip; no work order of the batch changed a file on the failure's path, so they "
            "landed")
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
    zone = batch_step_zone(team, land, name)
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
        failing = _batch_refusals([result for result in run["results"]
                                   if step_failed(result["outcome"]) and not step_refused(result["outcome"])])
        with land.FindingsLock(team):
            requests = [_record(team, land, items, run, result, wos) for result in failing]
        for request in filter(None, requests):
            team.notify(request[0], "REQUEST", request[1])
    except Exception as ex:
        team.log({"time": land.now(), "wos": wos, "batch_finding_error": f"{type(ex).__name__}: {ex}"})
