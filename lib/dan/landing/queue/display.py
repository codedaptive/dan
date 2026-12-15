import datetime as dt
import json

from dan.landing.queue.entries import (
    entries,
    prune_queue,
    queue_priorities,
    read_entries,
)
from dan.landing.shared.commands import now
from dan.landing.validation.stages import running_batch_wos
from dan.paths.lane import safe
from dan.ports.landing import LandingPorts


def entry_waits(team, entry: dict, running: set[str], ahead: int, *, ports: LandingPorts) -> dict:
    """What a queued entry waits for, the first that applies: its hold, the batch running now, its pending Stage 3
    review, its turn, or its review value. Returns {"text": the queue line's waits state, "asked": the review's ISO
    request time or None, "names": the pending reviewers}; queue --waiting-on filters on names and orders by asked.
    running is the work orders of the batch running for its team (running_batch_wos); ahead is the count of ready
    entries before it in take order."""
    hold = entry.get("hold")
    if isinstance(hold, dict):
        return _waits(f"held by {hold['by']} {ports.hold_stamp(hold['at'])}: {hold['because']}")
    if hold:
        # A hold of True: a hold written without a reason, such as an entry held before holds carried one.
        return _waits("held, no reason recorded")
    if running & set(entry["wos"]):
        return _waits("the batch now running")
    review = entry.get("review")
    if review == "pending":
        return _pending_review(team, entry["wos"], ports=ports)
    if review == "land":
        return _waits(f"its turn (reviewed, {ahead} ahead)")
    return _waits(f"review {review}")


def _waits(text, asked=None, names=()):
    return {"text": text, "asked": asked, "names": list(names)}


def _pending_review(team, wos, *, ports: LandingPorts):
    """The reviewers still "pending" across the members' Stage 3 records, asked at the earliest request among them.
    "review, no request recorded" covers both an entry with no readable request and one whose reviewers are all done
    but whose review is not yet "land". A record missing, or unreadable while queue_stage3 rewrites it, is skipped."""
    names, asked = [], []
    for wo in wos:
        try:
            rec = json.loads(ports.files.read_text(team.dir / "reviews" / f"{safe(wo)}.json"))
        except (OSError, ValueError):
            continue
        pending = [n for n, v in (rec.get("reviewers") or {}).items() if v == "pending"]
        if pending and rec.get("requested"):
            names += [n for n in pending if n not in names]
            asked.append(rec["requested"])
    if not names:
        return _waits("review, no request recorded")
    first = min(asked, key=dt.datetime.fromisoformat)
    minutes = int((dt.datetime.fromisoformat(now(ports)) - dt.datetime.fromisoformat(first)).total_seconds() // 60)
    since = f"{minutes} min" if minutes < 60 else f"{minutes // 60} h"
    owners = [f"{n}'s" for n in names]
    who = owners[0] if len(owners) == 1 else ", ".join(owners[:-1]) + " and " + owners[-1]
    return _waits(f"{who} review, asked {ports.hold_stamp(first)} ({since})", first, names)


def queue_rows(team, queued: dict, *, ports: LandingPorts) -> list[tuple[str, dict]]:
    """The queue's lines in take order (D575: land-next's entries, then priority, then queue order), each with what its
    entry waits for (entry_waits): (line ending `waits: <state>`, the waits dict). queued maps entry path to entry."""
    priorities = queue_priorities(team, queued, ports=ports)
    running = running_batch_wos(ports, str(team.manifest))
    rows, ready = [], 0
    for p, e in sorted(queued.items(), key=lambda item: priorities[item[0]]):
        waits = entry_waits(team, e, running, ready, ports=ports)
        ready += not e.get("hold") and e.get("review") == "land"
        rows.append((f"{p.stem}  prio {'next' if priorities[p] < 0 else priorities[p]}  "
                     f"{'HELD ' if e.get('hold') else ''}{e['queued']}  {'  '.join(e['wos'])}  waits: {waits['text']}",
                     waits))
    return rows


def waiting_rows(rows: list[tuple[str, dict]], name: str) -> list[tuple[str, dict]]:
    """The queue_rows rows whose entry waits on name's review (any case), oldest request first. sorted is stable, so
    entries asked at the same time keep their take order."""
    name = name.casefold()
    return sorted((row for row in rows if name in (n.casefold() for n in row[1]["names"])),
                  key=lambda row: dt.datetime.fromisoformat(row[1]["asked"]))


def cmd_queue(team, a, *, ports: LandingPorts):
    """List the queue in the order queue-run takes it (queue_rows), then the held v5.5 squashes (held_squash_rows).
    Each line ends with `waits: <state>` (entry_waits). --waiting-on NAME keeps the entries waiting on NAME's review,
    oldest request first (waiting_rows), and lists no held squash. The fields before `waits:` keep their form:
    sessions and tools read these lines, so the form is kept stable."""
    prune_queue(team, ports=ports)
    queued = read_entries(entries(team, ports=ports), ports=ports)
    rows = queue_rows(team, queued, ports=ports)
    if a.waiting_on:
        rows = waiting_rows(rows, a.waiting_on)
        if not rows:
            print(f"nothing waits on {a.waiting_on}")
        for line, _ in rows:
            print(line)
        return
    held = ports.held_squash_rows(team)
    if not rows and not held:
        print("queue empty")
    for line, _ in rows:
        print(line)
    for line in held:
        print(line)
