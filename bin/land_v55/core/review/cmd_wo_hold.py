# cmd_wo_hold: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_wo_hold(team, a):
    """Mark an open work order as held on purpose, with the ruling or reason, so patrol's STALLED WORK ORDER skips it
    (moot #3921, 2026-11-12: v2-SubstrateTypes carries R-295's HLC MAJOR, kept on its branch by R-340 item 2 and R-341
    item 4 until Bob decides, and woke Orc-Moot every patrol round). --release lifts the mark. With no work order:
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
    rec = team.wo(a.wo)
    if a.release:
        if not rec.pop("held", None):
            die(f"{a.wo} is not held", 2)
        team.save_wo(rec)
        print(f"{a.wo}: released; patrol reports it again when it stalls")
        return
    because = (a.because or "").strip() or die("say why with --because (the ruling numbers, or what it waits for)", 2)
    rec["held"] = {"because": because, "at": now()}
    team.save_wo(rec)
    print(f"{a.wo}: held ({because}); patrol skips it until wo-hold {a.wo} --release")
