from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def skip_validation(team: Team, C: str, P: str) -> dict:
    """Record that C needs no validation run: nothing since the last pass P changed product code or a validation test
    (SPEC v5.5 Stage 7 step 1, creator #7311). The passing row it appends to validation-results.jsonl, tagged v54 as
    validate_one tags a non-lab row, lets v5.4's promote of C go ahead; a "skipped run" line goes to the load-failure
    log. Nothing is sent and no finding changes. Returns the row."""
    row = {"time": host.now(), "commit": C, "result": "pass", "seconds": 0, "tests": [], "skipped": True,
           "last_pass": P}
    if not team.lab:
        row["v54"] = True
    with (team.dir / "validation-results.jsonl").open("a") as file:
        file.write(host.json.dumps(row) + "\n")
    host.append_load_log(team, {
        "time": row["time"], "kind": "skipped run", "rule": 5, "commit": C, "last_pass": P,
        "reason": f"rule 5: nothing since the last pass {P[:10]} changed product code or a validation test, so no "
                  f"run started (SPEC v5.5 Stage 7 step 1, creator #7311)"})
    return row
