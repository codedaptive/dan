# cmd_land_hold: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_land_hold(team, a):
    """Hold a queue entry out of queue-run with who held it, when and why (queue prints it), or release it. A
    land-hold needs a reason and records who held it and when. A hold written without a reason (a bare true) shows
    in queue as `held, no reason recorded`. Under [land] v55, a.wo that names no queue entry is taken as a change. A
    hold (hold_squash) needs it to be a zone's squash out, else exit 5, and holds that squash out of every batch and out of a land-change that names it; a
    release (release_squash) lifts the hold recorded under it. An unknown name (unknown_revision) is `not queued`,
    exit 5, unless a release finds a hold recorded under that name; any other library fault exits 1. The reason is
    asked for before the library runs."""
    p = entry_path(team, a.wo)
    if p is None:
        team.v55 or die(f"{a.wo} is not queued")
        if a.release:
            return release_squash(team, a.wo)
        return hold_squash(team, a.wo, _land_hold_because(a))
    e = json.loads(p.read_text())
    if a.release:
        e.pop("hold", None) or die(f"{a.wo} is not held", 2)
        p.write_text(json.dumps(e, indent=1) + "\n")
        print(f"{a.wo}: released")
        return
    because = _land_hold_because(a)
    e["hold"] = {"by": os.environ.get("CODETEAM_SESSION", "?"), "at": now(), "because": because}
    p.write_text(json.dumps(e, indent=1) + "\n")
    print(f"{a.wo}: held ({because})")


def _land_hold_because(a):
    return (a.because or "").strip() or die(
        f"say why, or release: land-hold {a.wo} --because '<reason>' | land-hold {a.wo} --release", 2)
