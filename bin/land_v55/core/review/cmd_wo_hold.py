# cmd_wo_hold: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_wo_hold(team, a):
    """Mark an open work order as held on purpose, with the ruling or reason, so patrol's STALLED WORK ORDER skips it
    (moot #3921, 2026-11-12: v2-SubstrateTypes carries R-295's HLC MAJOR, kept on its branch by R-340 item 2 and R-341
    item 4 until Bob decides, and woke Orc-Moot every patrol round). --release lifts the mark, and also a land-hold
    on the work order's queue entry, so one release undoes either hold. With no work order:
    list the held ones. The mark also takes the work order out of patrol's running-lead count (which SERIAL and IDLE
    WITH WORK judge) and out of DEAD LEAD judgement; it can still be pulled, landed or retired."""
    if not a.wo:
        for f in sorted((team.dir / "wo").glob("*.json")):
            if f.name.endswith((".landed.json", ".retired.json")):
                continue
            try:
                rec = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            if rec.get("held"):
                print(f"{rec['wo']}  {rec['zone']}  held {rec['held']['at']}: {rec['held']['because']}")
        return
    if a.release:
        _wo_hold_release(team, a)
        return
    rec = team.wo(a.wo)
    because = (a.because or "").strip() or die("say why with --because (the ruling numbers, or what it waits for)", 2)
    rec["held"] = {"because": because, "at": now()}
    team.save_wo(rec)
    print(f"{a.wo}: held ({because}); patrol skips it until wo-hold {a.wo} --release")


def _wo_hold_release(team, a):
    """Lift the record's held mark and the queue entry's land-hold (cmd_land_hold's "hold" record); refuse when neither is set."""
    rec = team.wo(a.wo)
    marked = rec.pop("held", None)
    p = entry_path(team, a.wo)
    e = json.loads(p.read_text()) if p else {}
    queued = e.pop("hold", False)
    if not (marked or queued):
        die(f"{a.wo} is not held", 2)
    if marked:
        team.save_wo(rec)
        print(f"{a.wo}: released; patrol reports it again when it stalls")
    if queued:
        p.write_text(json.dumps(e, indent=1) + "\n")
        print(f"{a.wo}: land-hold on its queue entry released")
