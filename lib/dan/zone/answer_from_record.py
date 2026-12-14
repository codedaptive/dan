"""Print and restamp a matching record, and log its answer at this commit when it may be."""
import datetime as dt
import json

from dan.zone.ports import local_time
from dan.timefmt.display import clock_text
from dan.zone.append_commit_record import append_commit_record
from dan.zone.commit_state import commit_state
from dan.zone.record_path import record_path
from dan.zone.run_group import test_group
from dan.zone.storage import write_in_place


def answer_from_record(root, key, rec, before, *, ports):
    """Print and restamp a matching record; log its answer at this commit only for a clean tree and matching group."""
    commit, clean = commit_state(root, ports=ports)
    group = test_group(ports.env)
    # A record written before D352 says "unit" for a run made with GROUP alone. Its key names the group (group= or
    # test-group=) and matched this run's, so the run was in this group: the label is corrected and saved.
    relabel = rec.get("group", "unit") == "unit" and group != "unit" and \
        bool({f"group={group}", f"test-group={group}"} & set(key.split()))
    if relabel:
        rec["group"] = group
    logged = bool(commit) and clean and rec.get("group", "unit") == group
    if logged:
        append_commit_record(root, key, rec | {"commit": commit, "clean": clean, "group": group,
                                             "time": local_time(ports.clock).isoformat(timespec="seconds")}, answered=True, ports=ports)
    when = clock_text(dt.datetime.fromisoformat(rec["time"]).timetuple())
    if rec.get("hash") == before:
        if relabel:
            write_in_place(record_path(root, key), json.dumps(rec, indent=1) + "\n", ports=ports)
        print(f"zone-test: {rec['result']} at {when} already recorded for this exact code; not run again", flush=True)
    else:
        # Nothing these tests can touch changed: the record stands for this tree too. Stamp it so
        # `zone-tool covered` (push-up) and test-status read it as current.
        rec["hash"] = before
        rec["restamped"] = local_time(ports.clock).isoformat(timespec="seconds")
        write_in_place(record_path(root, key), json.dumps(rec, indent=1) + "\n", ports=ports)
        print(f"zone-test: {rec['result']} at {when} already recorded; nothing these tests touch has changed "
              f"since; not run again", flush=True)
    # The record file keeps the commit its run was made at; landing reads the commit log, so say what went there
    # (Orc-Moot #4479, D513: a lane read the record file's old commit and took a logged answer for a missing one).
    if commit:
        why = "" if logged else (": the tree has uncommitted or untracked changes; commit them and run again"
                                 if not clean else f": the record is {rec.get('group', 'unit')}-group, this run {group}")
        print(f"zone-test: {'logged' if logged else 'not logged'} as {group} evidence at commit {commit[:10]}, "
              f"which landing reads (zone-tool commit-record){why}", flush=True)
    for l in (rec.get("counts") or []) + ([] if rec["result"] == "PASS" else ["--- last lines of that run ---"] + (rec.get("tail") or [])[-25:]):
        print(f"  {l}", flush=True)
    return rec.get("exit", 0 if rec["result"] == "PASS" else 1)
