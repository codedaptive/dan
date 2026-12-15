"""Orders for landing reviews."""
import json
import re

from dan.landing.landing.workspace import Lock
from dan.landing.queue.entries import entry_path
from dan.landing.review.fixes import check_fix_ids
from dan.landing.shared.commands import die, now
from dan.ports.landing import LandingPorts

from .records import feature_of, load_feature, save_feature


def tag_wo(team, rec, feature, fixes, replace=False, *, ports: LandingPorts):
    """Tag a work order with its feature and the findings and slow-tests follow-ups it fixes. Every id in fixes must
    be an open finding or an open slow-tests follow-up, and is checked before tag_wo changes rec or the feature file
    (a land's caller has already updated the record by then). A land (replace=True) with fixes makes them the whole
    list, removing a list left empty, and keeps both lists when fixes is absent or empty; wo-tag (replace=False) adds
    to them."""
    check_fix_ids(ports, team, fixes)
    if feature:
        if not re.fullmatch(r"[A-Za-z0-9._-]+", feature):
            die(ports, f"feature name {feature!r}: letters, digits, '.', '_' and '-' only")
        rec["feature"] = feature
        with Lock(ports, team):
            fr = load_feature(team, feature, ports=ports)
            fr["tagged"] = True
            save_feature(team, fr, ports=ports)
    if not fixes:
        return
    slow = {fid for fid in fixes if re.fullmatch(r"slow#\d+", fid)}
    for key, ids in (("fixes", set(fixes) - slow), ("slow_fixes", slow)):
        kept = ids if replace else ids | set(rec.get(key, []))
        if kept:
            rec[key] = sorted(kept)
        else:
            rec.pop(key, None)


def cmd_wo_tag(team, a, *, ports: LandingPorts):
    rec = team.wo(a.wo)
    tag_wo(team, rec, a.feature, a.fixes, ports=ports)
    team.save_wo(rec)
    fixed = [*rec.get("fixes", []), *rec.get("slow_fixes", [])]
    print(f"{a.wo}: feature {feature_of(rec)}" + (f"; fixes {', '.join(fixed)}" if fixed else ""))


def cmd_wo_hold(team, a, *, ports: LandingPorts):
    """Mark an open work order as held on purpose, with the ruling or reason, so patrol's STALLED WORK ORDER skips it
    (moot #3921, 2026-11-12: v2-SubstrateTypes carries R-295's HLC MAJOR, kept on its branch by R-340 item 2 and R-341
    item 4 until Bob decides, and woke Orc-Moot every patrol round). --release lifts the mark, and also a land-hold
    on the work order's queue entry, so one release undoes either hold. With no work order:
    list the held ones. The mark also takes the work order out of patrol's running-lead count (which SERIAL and IDLE
    WITH WORK judge) and out of DEAD LEAD judgement; it can still be pulled, landed or retired."""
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
    """Lift the record's held mark and the queue entry's land-hold (cmd_land_hold's "hold" record); refuse when neither is set."""
    rec = team.wo(a.wo)
    marked = rec.pop("held", None)
    p = entry_path(team, a.wo, ports=ports)
    e = json.loads(ports.files.read_text(p)) if p else {}
    queued = e.pop("hold", False)
    if not (marked or queued):
        die(ports, f"{a.wo} is not held", 2)
    if marked:
        team.save_wo(rec)
        print(f"{a.wo}: released; patrol reports it again when it stalls")
    if queued:
        ports.files.write_text(p, json.dumps(e, indent=1) + "\n")
        print(f"{a.wo}: land-hold on its queue entry released")
