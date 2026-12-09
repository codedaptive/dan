from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zit_slow_tests(team: Team, folder: Path, zone: str, results: list[dict]) -> None:
    """Flag a zone's ZIT run whose test steps ran over the limit (R-35; production D463's slow_tests_flag): log the
    flag with the zone's commit (@- in folder, its HEAD; "unknown" when it cannot be read) and report it through report_slow_tests
    as source G4, whose REQUEST asks for the fix in the zone's next squash (slow_squash_request). A step's run is its
    zone-test records' intervals (its "records", resolved against folder; one record_row each), so time outside them
    (the queue, a lock, a sweep before zone-tool's clock) is not counted. A record that cannot be read, or whose time
    is before the second the step started in, is not its run; a record named twice is read once, as the file holds
    its last run. The step's "queued" rides on its first record row, for the flag's queued_s. A step with no record
    it ran keeps its stage2_record row. Under the limit: nothing. A flag, never a hold: any other error is logged and
    nothing raises."""
    try:
        flag = host.slow_tests_flag([row for result in results for row in _step_rows(folder, result)])
        if flag is None:
            return
        try:
            commit = host.codeteam_jj.resolve_revision(folder, "@-", config=host.jj_config(team))[1]
        except Exception:
            commit = "unknown"
        team.log({"time": host.now(), "zit": f"zone/{zone}", "commit": commit, "slow_tests": flag})
        host.report_slow_tests(team, flag, f"zit zone/{zone}", "G4", {"wo": f"zone/{zone}", "stage": "G4",
                                                                       "commit": commit},
                               request=host.slow_squash_request)
    except Exception as ex:
        team.log({"time": host.now(), "zit": f"zone/{zone}", "slow_tests_error": f"{type(ex).__name__}: {ex}"})


def _step_rows(folder: Path, result: dict) -> list[dict]:
    """The step's rows: a record_row per record it ran, the first carrying its "queued", else its one stage2_record
    row."""
    paths = dict.fromkeys(folder / path for path in result.get("records", ()))
    records = [record for record in map(_read_record, paths) if record and _ran_in(record, result)]
    if not records:
        return host.stage2_record([result])
    rows = [host.record_row(result["name"], record) for record in records]
    if "queued" in result:
        rows[0]["queued"] = result["queued"]
    return rows


def _read_record(path: Path) -> dict | None:
    """The record at path, or None when it cannot be read or parsed."""
    try:
        return host.json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _ran_in(record: dict, result: dict) -> bool:
    """Whether the record's run began at or after the step's start, to the whole second (zone-tool writes the record's
    time in whole seconds, so a run that began in the step's own second still counts); a step with no "start" keeps
    every record."""
    return ("start" not in result
            or host.dt.datetime.fromisoformat(record["time"]).timestamp() >= int(result["start"]))
