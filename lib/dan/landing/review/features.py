"""Features for landing reviews."""
import datetime as dt
import json

from dan.landing.shared.commands import now
from dan.landing.shared.records import open_records
from dan.landing.shared.tool_made import tool_made
from dan.ports.landing import LandingPorts

from .findings import close_named_fixes, findings_path
from .records import feature_of, guard_name, load_feature, save_feature


def ra(team):
    """Feature review settings and the window for the first-time landing report."""
    c = team.cfg.get("review_after") or {}
    return {"enabled": bool(c.get("enabled", True)), "first_time_days": float(c.get("first_time_days", 7)),
            "feature_wait_hours": float(c.get("feature_wait_hours", 4)), "owners": c.get("owners")}


def owners(team):
    """Feature test writers present on the team; the guard reviews before landing. Perkins is not an owner: he reviews
    landed work when his orchestrator asks (D561)."""
    names = {x.get("name") for x in team.m.get("assistants", [])}
    want = ra(team)["owners"] or ["Nagatha"]
    guard = guard_name(team)
    return [o for o in want if o not in (guard, "Perkins") and o in names]


def open_tagged(team, f, *, ports: LandingPorts):
    return [p.stem for p, rec in open_records(ports, team) if rec.get("feature") == f]


def unreviewed(fr):
    done = {w for r in fr["rounds"] for w in r["wos"]}
    return [x for x in fr["landed"] if x["wo"] not in done]


def features_due_locked(team, force: str | None = None, *, ports: LandingPorts) -> list:
    from dan.landing.landing.workspace import Lock

    with Lock(ports, team):
        return features_due(team, force=force, ports=ports)


def features_due(team, force=None, *, ports: LandingPorts):
    """Start a review round for every feature that is complete: a feature of one at once; a tagged feature when
    feature-done was said and none of its work orders is open, or none is open and its last landing is older than
    feature_wait_hours. One REQUEST per owner for all features started together."""
    if not ra(team)["enabled"]:
        return []
    wait = ra(team)["feature_wait_hours"] * 3600
    started = []
    for p in sorted(ports.files.glob(team.dir / "features", "*.json")):
        try:
            fr = json.loads(ports.files.read_text(p))
        except ValueError:
            continue
        todo = unreviewed(fr)
        if not todo:
            continue
        if fr.get("tagged") and fr["feature"] != force:
            if open_tagged(team, fr["feature"], ports=ports):
                continue
            last = max(dt.datetime.fromisoformat(x["time"]).timestamp() for x in todo)
            if not fr.get("done") and ports.clock.now() - last < wait:
                continue
        rnd = {"n": len(fr["rounds"]) + 1, "time": now(ports), "wos": [x["wo"] for x in todo], "reviewed": {}}
        fr["rounds"].append(rnd)
        save_feature(team, fr, ports=ports)
        started.append((fr, rnd, todo))
    if started:
        notify_owners(team, started)
    return started


def notify_owners(team, started):
    m = team.manifest

    def text(sel):
        lines = []
        for fr, rnd, todo in sel:
            wos = "; ".join(f"{x['wo']} (zone {x['zone']}, {str(x['hash'] or '')[:10]}, "
                            f"passed integration check)" for x in todo)
            lines.append(f"feature {fr['feature']} round {rnd['n']}: {wos}; findings file {findings_path(team, fr['feature'])}")
        return (f"Review after landing ({len(sel)} feature{'s' if len(sel) > 1 else ''}): " + " | ".join(lines) +
                f". Diff of one work order: git -C {team.repo} log --no-merges -p <base>..refs/landed/<wo>. "
                "Read the findings file first; to agree with an "
                f"entry: codeteam-land {m} finding <feature> --same-as <id>. New finding: codeteam-land {m} finding <feature> "
                f"--wo <wo> [--wo <wo2>] --zone <zone> --where <file:line> --severity 1|2|3 --kind <kind> --what <text> "
                f"[--belongs <where it belongs>]. When done with a feature: codeteam-land {m} reviewed <feature>.")

    for o in owners(team):
        extra = ""
        if o == "Nagatha":
            extra = (f" Layer check: codeteam-land {m} layers --feature <feature>. Validation results by commit: "
                     f"{team.dir / 'validation-results.jsonl'}.")
        team.notify(o, "REQUEST", text(started) + extra)


def after_landing(team, recs, *, ports: LandingPorts):
    """Close named fixes and register feature rounds for test-writing work after landing."""
    for rec in recs:
        close_named_fixes(team, rec, ports=ports)
    if not ra(team)["enabled"]:
        return
    for rec in recs:
        if tool_made(rec.get("made_by")):
            continue
        fr = load_feature(team, feature_of(rec), ports=ports)
        fr["landed"].append({"wo": rec["wo"], "zone": rec["zone"], "hash": rec.get("landed_commit"), "time": now(ports),
                             "review": "before"})
        save_feature(team, fr, ports=ports)
    features_due(team, ports=ports)


def cmd_feature_done(team, a, *, ports: LandingPorts):
    from dan.landing.landing.workspace import Lock

    with Lock(ports, team):
        fr = load_feature(team, a.feature, ports=ports)
        fr["done"] = True
        fr["tagged"] = True
        save_feature(team, fr, ports=ports)
    left = open_tagged(team, a.feature, ports=ports)
    started = [] if left else features_due_locked(team, force=a.feature, ports=ports)
    print(f"feature {a.feature}: done" + (f"; review starts when {', '.join(left)} land" if left else
                                         "; review started" if started else "; nothing landed to review"))
