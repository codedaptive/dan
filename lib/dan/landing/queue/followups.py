import json
import re
from collections.abc import Callable, Iterable
from functools import partial
from pathlib import Path

from dan.landing.queue.timing import SLOW_TESTS_LIMIT_S, ZONE_TEST_PREFIXES, slow_tests_note, slowest_steps
from dan.landing.reach.paths import in_zone, zone_of_file
from dan.landing.shared.commands import now
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.review.findings import REPEAT_HOURS, reported_repeat
from dan.manifest.seat_display import seat_display


def slow_tests_path(team) -> Path:
    """The slow-tests follow-ups, a list of entries (R-26)."""
    return team.dir / "slow-tests.json"


def load_slow_tests(team, *, ports: LandingPorts) -> list[dict]:
    """The slow-tests follow-ups; [] when the file is missing or does not parse (R-26)."""
    try:
        return json.loads(ports.files.read_text(slow_tests_path(team)))
    except (OSError, ValueError):
        return []


def zone_session(team, zone: str) -> str:
    """The session that takes a zone's work: the orchestrator for "orc", else the zone's coordinator (R-26)."""
    return team.c("orchestrator", "orc") if zone == "orc" else seat_display(team.m, zone, (zone,))


def designer_session(team) -> str:
    """The team's first designer, who reviews a follow-up's report; the orchestrator when there is none (R-35)."""
    return next((a["name"] for a in team.m.get("assistants") or [] if a.get("role") == "designer"),
                team.c("orchestrator", "orc"))


def step_owner(team, name: str, *, ports: LandingPorts) -> str:
    """The zone whose tests a test step ran: the zone it names, or the zone owning its folder, else "orc" (R-26)."""
    if name.startswith(ZONE_TEST_PREFIXES):
        return name.split(" ", 1)[1].split(" (", 1)[0]
    return zone_of_file(team, name.split(" (", 1)[1][:-1]) or "orc"


def followup_zone(team, step: str, own: str | None, changed: Iterable[str], *, ports: LandingPorts) -> str:
    """The zone that gets a slow landing's follow-up (R-35): the slowest step's zone when it holds a file the landing
    changed, or when the work order's own zone is not known; otherwise the work order's own zone, whose change made
    the landing wide (Bob, Q-slow-owner (b), creator #4612, D548: moot's tooling change reached 39 zones and
    GeniusLocusKit got slow#17 for its own step, which the change never touched). "orc", step_owner's zone for a
    folder no zone owns, holds a changed file that no zone owns."""
    slowest = step_owner(team, step, ports=ports)
    if not own or own == slowest:
        return slowest
    if slowest == "orc":
        held = any(zone_of_file(team, f) is None for f in changed)
    else:
        held = any(in_zone(team, f, slowest) for f in changed)
    return slowest if held else own


def open_slow_followup(team, flag: dict, source: dict, when: str, changed: Iterable[str], *, ports: LandingPorts) -> tuple[dict, bool]:
    """Open a follow-up for followup_zone's zone (source's "zone" is the work order's own; changed, the files the
    landing changed), unless that zone has one open, or one whose report on the same slowest step landed within
    REPEAT_HOURS, which records the flag under `seen_again` instead: (entry, opened) (R-26: one open follow-up per
    zone; D499, D548)."""
    from dan.landing.review.findings import FindingsLock

    zone = (source["zone"] if "result_ids" in flag else
            followup_zone(team, flag["steps"][0]["step"], source.get("zone"), changed, ports=ports))
    evidence = ({"result_ids": flag["result_ids"]} if "result_ids" in flag else {"total_s": flag["total_s"]})
    with FindingsLock(team, ports=ports):
        items = load_slow_tests(team, ports=ports)
        found = next((x for x in items if x.get("zone") == zone and x.get("state") == "open"), None)
        if found:
            return found, False
        repeat = reported_repeat(items, zone, flag["steps"][0]["step"], when)
        if repeat:
            repeat.setdefault("seen_again", []).append({"when": when, "from": source, **evidence})
            save_record(ports, slow_tests_path(team), items)
            return repeat, False
        n = 1 + max((int(x["id"][5:]) for x in items if re.fullmatch(r"slow#\d+", x.get("id", ""))), default=0)
        entry = {"id": f"slow#{n}", "zone": zone, "opened": when, "from": source, **evidence,
                 "steps": [{"step": s["step"]} for s in flag["steps"]] if "result_ids" in flag else flag["steps"], "state": "open", "closed": None, "closed_by": None}
        save_record(ports, slow_tests_path(team), items + [entry])
    return entry, True


def report_proof_time(ports, team, tests, stage, commit, zone):
    """Use live per-test timings, retaining just the ordered test names and store references."""
    ran = sorted((row for row in tests if not row["answered"] and row["result_id"] and row["seconds"]),
                 key=lambda row: -row["seconds"])
    total = sum(row["seconds"] for row in ran)
    if total <= SLOW_TESTS_LIMIT_S:
        return
    ids = [row["result_id"] for row in ran]
    flag = {"total_s": total, "result_ids": ids,
            "steps": [{"step": row["test"], "run_s": row["seconds"]} for row in ran]}
    source = {"zone": zone, "stage": stage, "wo": f"zone/{zone}", "commit": commit}
    team.log({"time": now(ports), "stage": stage, "commit": commit, "result_ids": ids})
    report_slow_tests(team, flag, zone, stage, source, ports=ports)


def slow_followup_request(team, entry: dict, *, ports: LandingPorts) -> str:
    """The REQUEST that routes a slow-tests follow-up to its zone as a work order (R-26). A follow-up that went to
    the work order's own zone, not the slowest step's, says why (D548)."""
    source = entry["from"]
    if "result_ids" in entry:
        return (f"SLOW TESTS FOLLOW-UP {entry['id']} | zone {entry['zone']} | {source['stage']} "
                f"at {source['commit'][:10]} | slowest: {entry['steps'][0]['step']} "
                f"(result {entry['result_ids'][0]}). Investigate and report the cause to the designer.")
    slowest = step_owner(team, entry["steps"][0]["step"], ports=ports)
    why = ("" if slowest == entry["zone"] else
           f" Its slowest tests are zone {slowest}'s, which holds no file this landing changed, so the follow-up is "
           "this work order's zone's: find what in its change made the landing reach that far.")
    return (f"SLOW TESTS FOLLOW-UP {entry['id']} | zone {entry['zone']} | ran in {source['wo']} at Stage "
            f"{source['stage']}, commit {source['commit'][:10]} | tests ran {entry['total_s'] / 60:.1f} min of run "
            f"time (R-35 limit 15) | slowest: {slowest_steps(entry['steps'])}.{why} Route it as a work order: find "
            "why these tests take that long and write it up in a report; the team's designer reviews it and takes it "
            f"to Bob if it needs a rule change. Land it with codeteam-land {team.manifest} land <wo> --fixes "
            f"{entry['id']}, which closes the follow-up. Nothing is held.")


def report_slow_tests(team, flag: dict | None, head: str, stage_label: str, source: dict, changed: Iterable[str]=(), *, request: Callable[[object, dict], str] | None=None, ports: LandingPorts) -> None:
    """Open or find the zone's follow-up (open_slow_followup: source carries the work order's own zone, changed the
    files the landing changed; v5.5's G4 and G7 sources carry no zone, so they pass none), tell the zone only when it
    was opened, with request(team, entry) as the REQUEST (slow_followup_request by default; a zone's ZITs and G7 pass
    slow_squash_request), and the orchestrator either way; logs any error and never raises (R-35: a flag, never a
    hold)."""
    if flag is None:
        return
    try:
        entry, opened = open_slow_followup(team, flag, source, now(ports), changed, ports=ports)
        if opened:
            message = partial(slow_followup_request, ports=ports) if request is None else request
            team.notify(zone_session(team, entry["zone"]), "REQUEST", message(team, entry))
            followup = f"follow-up {entry['id']} opened for zone {entry['zone']}"
        elif entry.get("state") == "open":
            followup = f"follow-up {entry['id']} is already open for zone {entry['zone']}"
        else:
            followup = (f"same slowest step as {entry['id']}, whose report landed in {entry['closed_by']}: no new "
                        f"follow-up within {REPEAT_HOURS} h of it, recorded on {entry['id']}")
        team.notify(team.c("orchestrator", "orc"), "NOTE", slow_tests_note(head, stage_label, flag, followup))
    except Exception as ex:
        team.log({"time": now(ports), "slow_tests_error": f"{type(ex).__name__}: {ex}"})


def close_slow_followups(team, rec: dict, when: str, *, ports: LandingPorts) -> None:
    """Close each open follow-up the landed work order fixes and tell the designer to review its report (R-26).
    An id that is absent or no longer open is left as it is, with no write and no NOTE, so a --with set whose members
    all carry one id closes it once, by the first member landed, and the designer hears once."""
    from dan.landing.review.findings import FindingsLock

    for fid in rec.get("slow_fixes") or []:
        with FindingsLock(team, ports=ports):
            items = load_slow_tests(team, ports=ports)
            item = next((x for x in items if x.get("id") == fid and x.get("state") == "open"), None)
            if item is None:
                continue
            item.update(state="closed", closed=when, closed_by=rec["wo"])
            save_record(ports, slow_tests_path(team), items)
        team.notify(designer_session(team), "NOTE",
                    f"{fid}'s report landed in {rec['wo']}: review it and take it to Bob if it needs a rule change")
