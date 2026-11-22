# conflict_hold: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def conflict_hold(team: Team, p: Path, recs: list[dict], files: list[str], conflicting_wo: str,
                  running: list[str], landed: list[str]) -> int:
    """Hold the set's queue entry for the work orders it conflicts with that are only in its integration run, not
    landed: nothing of theirs is on the base to merge yet. The entry and each record's "queued" stay and no bounce is
    written; release_conflict_holds lifts the hold once none of `running` is queued (it landed or bounced)."""
    entry = json.loads(p.read_text())
    entry["hold"] = True
    entry["held_for"] = running
    p.write_text(json.dumps(entry, indent=1) + "\n")
    for rec in recs:
        if rec["wo"] == conflicting_wo:
            text = (f"{rec['wo']} did not land: conflict in {', '.join(files)}; conflicts with {', '.join(running)}, "
                    "in its integration run, not landed"
                    + (f"; and with landed work orders {', '.join(landed)}" if landed else "")
                    + f". Held until {'it lands or bounces' if len(running) == 1 else 'they land or bounce'}; "
                      f"queue-run tries {rec['wo']} again then.")
        else:
            text = (f"{rec['wo']} did not land: held because {conflicting_wo} conflicts with {', '.join(running)}, "
                    "in its integration run, not landed; queue-run tries the set again when that lands or bounces.")
        team.notify(team.c("orchestrator", "orc") if rec["zone"] == "orc" else f"Coord-{rec['zone']}", "NOTE", text)
    team.log({"time": now(), "wos": [rec["wo"] for rec in recs], "result": "held", "held_for": running})
    print(f"{', '.join(rec['wo'] for rec in recs)}: held for {', '.join(running)}")
    return CONFLICT
