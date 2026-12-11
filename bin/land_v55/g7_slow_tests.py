from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_slow_tests(team: Team, folder: Path, rec: dict) -> None:
    """Flag a landing whose G7 integration tests ran over the limit (production's slow_tests_flag), from the test
    records in folder (.test-record*.json) written since the landing (rec["time"]). A record belongs to the first
    step of rec["g7"] whose command names it: `--key <its key>`, or `DIR=<d>` when its key starts "one <d>" and its
    group is integration; each record counts once. A record's seconds is its run time, build included, with no queue
    or lock wait: zone-tool starts its clock inside the job, after both waits, and records now minus that start. Rows
    run side by side count once, and the build is left out. Over the limit:
    log the flag naming every member's change (landing_members, joined ", ") and the landing's commit (a batch's
    position, a squash's commit), and report it through report_slow_tests as source G7 with every member's zone as
    its wo, whose REQUEST asks for the fix in the zone's next squash (slow_squash_request). No G7 steps, or under the
    limit: nothing. A flag, never a hold: any error is logged, naming the changes as the flag does once they are
    read (before that, rec's change_id), and nothing raises."""
    steps = rec.get("g7", [])
    if not steps:
        return
    name = rec.get("change_id")
    try:
        members = host.landing_members(rec)
        name = ", ".join(member["change_id"] for member in members)
        flag = host.slow_tests_flag(_rows(folder, steps, host.dt.datetime.fromisoformat(rec["time"])))
        if flag is None:
            return
        commit = rec["position"] if "batch" in rec else rec["commit"]
        team.log({"time": host.now(), "g7": name, "commit": commit, "slow_tests": flag})
        host.report_slow_tests(team, flag, f"g7 {name}", "G7",
                               {"wo": ", ".join(f"zone/{member['zone']}" for member in members), "stage": "G7",
                                "commit": commit},
                               request=host.slow_squash_request)
    except Exception as e:
        team.log({"time": host.now(), "g7": name, "slow_tests_error": f"{type(e).__name__}: {e}"})


def _rows(folder: Path, steps: list[dict], since: object) -> list[dict]:
    """One slow-tests row per record in folder written at or after `since` that a step's command names, against the
    first such step, in the records' file-name order. A row carries the record's start and end (epoch seconds: the
    record's time, plus its seconds) and, when the record has a number in build_seconds, that as its build
    (record_row)."""
    words = [host.shlex.split(step["command"]) for step in steps]
    rows = []
    for path in sorted(folder.glob(".test-record*.json")):
        record = host.json.loads(path.read_text())
        if host.dt.datetime.fromisoformat(record["time"]) < since:
            continue
        step = next((s for s, w in zip(steps, words) if _names(w, record)), None)
        if step is not None:
            rows.append(host.record_row(step["step"], record))
    return rows


def _names(words: list[str], record: dict) -> bool:
    """Whether a command's words name the record: `--key <key>`, or `DIR=<d>` for an integration record keyed
    "one <d> ..." (zone-test-one's key)."""
    if record["key"] in {value for flag, value in zip(words, words[1:]) if flag == "--key"}:
        return True
    dirs = {w[len("DIR="):] for w in words if w.startswith("DIR=")}
    return record.get("group") == "integration" and record["key"].split()[:2] in [["one", d] for d in dirs]
