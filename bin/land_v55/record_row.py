from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def record_row(step: str, record: dict) -> dict:
    """The slow-tests row of one zone-test record against step: its result, its seconds as "ran", its run on the
    clock as "start" and "end" (epoch seconds: the record's time, plus its seconds) and, when the record has a number
    in build_seconds, that as its "build"."""
    start = host.dt.datetime.fromisoformat(record["time"]).timestamp()
    row = {"step": step, "result": record["result"].lower(), "seconds": record["seconds"], "ran": record["seconds"],
           "start": start, "end": start + record["seconds"]}
    build = record.get("build_seconds")
    if isinstance(build, (int, float)) and not isinstance(build, bool):
        row["build"] = build
    return row
