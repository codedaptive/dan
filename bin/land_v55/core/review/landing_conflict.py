# landing_conflict: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def landing_conflict(team: Team, p: Path, recs: list[dict], files: list[str], conflicting_wo: str,
                     landed_wos: list[str]) -> int:
    """Keep the trees and send the set back. Resolution waits for proven integration, except in a lab, where work
    whose landed.log row has a hash is already on the base and the lead merges it at once (a lab never promotes;
    D468). The notice says "on {integration} already" only when every conflicting work order has a hashed
    landed.log row; one without is in its integration run, not landed, and the lead waits until it lands or bounces."""
    p.unlink()
    for rec in recs:
        rec.pop("queued", None)
        team.save_wo(rec)
        bounce = team.dir / "wo" / f"{rec['wo']}.bounce.txt"
        if rec["wo"] == conflicting_wo:
            bounce.write_text("\n".join(files) + "\n")
            text = _conflict_text(team, rec["wo"], files, landed_wos)
        else:
            text = (f"{rec['wo']} did not land: the set was sent back because {conflicting_wo} conflicted. "
                    f"Once {conflicting_wo} is resolved, run land again with the set.")
            bounce.write_text(text + "\n")
        team.notify(team.c("orchestrator", "orc") if rec["zone"] == "orc" else f"Coord-{rec['zone']}", "NOTE", text)
    team.log({"time": now(), "wos": [rec["wo"] for rec in recs], "result": "conflict",
              "reason": f"conflict in {', '.join(files)}"})
    print(f"{', '.join(rec['wo'] for rec in recs)}: conflict in " + ", ".join(files))
    return CONFLICT


def _conflict_text(team: Team, wo: str, files: list[str], landed_wos: list[str]) -> str:
    """The conflicting work order's notice: what it conflicts with, split into landed and still running."""
    on_base = {w for row in read_landing_rows(team) if row.get("hash") for w in row.get("wos", [])}
    running = [w for w in landed_wos if w not in on_base]
    if not running:
        return (f"{wo} did not land: conflict in {', '.join(files)} with landed work orders "
                f"{', '.join(landed_wos) or '(none recorded)'}. "
                + (f"They are on {team.integration} already: merge {team.integration} now (wo-pull {wo}), "
                   "resolve in the same work order tree and run land again." if team.lab else
                   "Do not merge landing: wait until those are promoted, "
                   "then merge integration, resolve in the same work order tree and run land again."))
    landed = [w for w in landed_wos if w in on_base]
    return (f"{wo} did not land: conflict in {', '.join(files)}; conflicts with {', '.join(running)}, "
            "in its integration run, not landed"
            + (f"; and with landed work orders {', '.join(landed)}" if landed else "") + ". "
            + ("Wait until it lands or bounces; if it lands, " if len(running) == 1 else
               "Wait until they land or bounce; if any lands, ")
            + (f"merge {team.integration} (wo-pull {wo}), resolve in the same work order tree, and run land again."
               if team.lab else "do not merge landing: wait until it is promoted, then merge integration, "
               "resolve in the same work order tree, and run land again."))
