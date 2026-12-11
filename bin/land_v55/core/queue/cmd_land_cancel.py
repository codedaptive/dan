# cmd_land_cancel: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_land_cancel(team, a):
    """Take a waiting entry out of the queue under the lock, not from under a running landing.
    Its work orders stay unlanded; each member's zone is told, and landed.log gets a "cancelled" row with the
    reason and the cancelling session."""
    with Lock(team):
        p = entry_path(team, a.wo) or die(f"{a.wo} is not queued")
        e = json.loads(p.read_text())
        p.unlink()
        team.log({"time": now(), "wos": e["wos"], "result": "cancelled", "reason": a.reason or "no reason given",
                  "by": os.environ.get("CODETEAM_SESSION", "?")})
    for w in e["wos"]:
        rec = team.wo(w)
        rec.pop("queued", None)
        team.save_wo(rec)
        team.notify(f"Coord-{rec['zone']}", "NOTE", f"{w} was taken out of the landing queue"
                    + (f": {a.reason}" if a.reason else "") + ". Its tree is as it was; queue it again with land.")
    print(f"cancelled: {', '.join(e['wos'])}")
