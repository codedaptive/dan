# cmd_land_hold: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_land_hold(team, a):
    """Hold a queue entry out of queue-run with who held it, when and why (queue prints it), or release it. A
    land-hold needs a reason and records who held it and when. The holds the landing tool sets for a moved branch
    (lane_hold_moved) carry none, and queue says so."""
    p = entry_path(team, a.wo) or die(f"{a.wo} is not queued")
    e = json.loads(p.read_text())
    if a.release:
        e.pop("hold", None) or die(f"{a.wo} is not held", 2)
        p.write_text(json.dumps(e, indent=1) + "\n")
        print(f"{a.wo}: released")
        return
    because = (a.because or "").strip() or die(
        f"say why, or release: land-hold {a.wo} --because '<reason>' | land-hold {a.wo} --release", 2)
    e["hold"] = {"by": os.environ.get("CODETEAM_SESSION", "?"), "at": now(), "because": because}
    p.write_text(json.dumps(e, indent=1) + "\n")
    print(f"{a.wo}: held ({because})")
