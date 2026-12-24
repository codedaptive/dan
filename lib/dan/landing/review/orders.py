"""Orders for landing reviews."""
import json

from dan.landing.shared.commands import die, now
from dan.ports.landing import LandingPorts


def cmd_wo_hold(team, a, *, ports: LandingPorts):
    """Mark an open work order as held on purpose, with the ruling or reason, so patrol's STALLED WORK ORDER skips it
    (moot #3921, 2026-11-12: v2-SubstrateTypes carries R-295's HLC MAJOR, kept on its branch by R-340 item 2 and R-341
    item 4 until Bob decides, and woke Orc-Moot every patrol round). --release lifts the mark. With no work order:
    list the held ones. The mark also takes the work order out of patrol's running-lead count (which SERIAL and IDLE
    WITH WORK judge) and out of DEAD LEAD judgement; it can still be pulled or joined."""
    if not a.wo:
        for f in sorted(ports.files.glob(team.dir / "wo", "*.json")):
            if f.name.endswith((".landed.json", ".retired.json")):
                continue
            try:
                rec = json.loads(ports.files.read_text(f))
            except (OSError, ValueError):
                continue
            if rec.get("held"):
                print(f"{rec['wo']}  {rec['zone']}  held {rec['held']['at']}: {rec['held']['because']}")
        return
    if a.release:
        _wo_hold_release(team, a, ports=ports)
        return
    rec = team.wo(a.wo)
    because = (a.because or "").strip() or die(ports, "say why with --because (the ruling numbers, or what it waits for)", 2)
    rec["held"] = {"because": because, "at": now(ports)}
    team.save_wo(rec)
    print(f"{a.wo}: held ({because}); patrol skips it until wo-hold {a.wo} --release")


def _wo_hold_release(team, a, *, ports: LandingPorts):
    """Lift the record's held mark; refuse when it is not set."""
    rec = team.wo(a.wo)
    marked = rec.pop("held", None)
    if not marked:
        die(ports, f"{a.wo} is not held", 2)
    team.save_wo(rec)
    print(f"{a.wo}: released; patrol reports it again when it stalls")
