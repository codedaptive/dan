# landing_conflict: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def landing_conflict(team: Team, p: Path, recs: list[dict], files: list[str], conflicting_wo: str,
                     landed_wos: list[str]) -> int:
    """Keep the trees and send the set back; resolution waits for proven integration, except in a lab, where the
    conflicting work is already on the base and the lead merges it at once (a lab never promotes; D468)."""
    p.unlink()
    for rec in recs:
        rec.pop("queued", None)
        team.save_wo(rec)
        bounce = team.dir / "wo" / f"{rec['wo']}.bounce.txt"
        if rec["wo"] == conflicting_wo:
            bounce.write_text("\n".join(files) + "\n")
            text = (f"{rec['wo']} did not land: conflict in {', '.join(files)} with landed work orders "
                    f"{', '.join(landed_wos) or '(none recorded)'}. "
                    + (f"They are on {team.integration} already: merge {team.integration} now (wo-pull {rec['wo']}), "
                       "resolve in the same work order tree and run land again." if team.lab else
                       "Do not merge landing: wait until those are promoted, "
                       "then merge integration, resolve in the same work order tree and run land again."))
        else:
            text = (f"{rec['wo']} did not land: the set was sent back because {conflicting_wo} conflicted. "
                    f"Once {conflicting_wo} is resolved, run land again with the set.")
            bounce.write_text(text + "\n")
        team.notify(team.c("orchestrator", "orc") if rec["zone"] == "orc" else f"Coord-{rec['zone']}", "NOTE", text)
    team.log({"time": now(), "wos": [rec["wo"] for rec in recs], "result": "conflict"})
    print(f"{', '.join(rec['wo'] for rec in recs)}: conflict in " + ", ".join(files))
    return CONFLICT
