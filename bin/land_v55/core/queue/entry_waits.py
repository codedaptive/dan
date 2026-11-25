# entry_waits: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def entry_waits(team, entry: dict, running: set[str], ahead: int) -> dict:
    """What a queued entry waits for, the first that applies: its hold, the batch running now, its pending Stage 3
    review, its turn, or its review value. Returns {"text": the queue line's waits state, "asked": the review's ISO
    request time or None, "names": the pending reviewers}; queue --waiting-on filters on names and orders by asked.
    running is the work orders of the batch running for its team (running_batch_wos); ahead is the count of ready
    entries before it in take order."""
    hold = entry.get("hold")
    if isinstance(hold, dict):
        return _waits(f"held by {hold['by']} {_stamp(hold['at'])}: {hold['because']}")
    if hold:
        # A hold of True: a hold written without a reason, such as an entry held before holds carried one.
        return _waits("held, no reason recorded")
    if running & set(entry["wos"]):
        return _waits("the batch now running")
    review = entry.get("review")
    if review == "pending":
        return _pending_review(team, entry["wos"])
    if review == "land":
        return _waits(f"its turn (reviewed, {ahead} ahead)")
    return _waits(f"review {review}")


def _waits(text, asked=None, names=()):
    return {"text": text, "asked": asked, "names": list(names)}


def _stamp(iso):
    # The record's own UTC offset, as written: no conversion to this machine's zone.
    return dt.datetime.fromisoformat(iso).strftime("%m-%d %H:%M")


def _pending_review(team, wos):
    """The reviewers still "pending" across the members' Stage 3 records, asked at the earliest request among them.
    "review, no request recorded" covers both an entry with no readable request and one whose reviewers are all done
    but whose review is not yet "land". A record missing, or unreadable while queue_stage3 rewrites it, is skipped."""
    names, asked = [], []
    for wo in wos:
        try:
            rec = json.loads((team.dir / "reviews" / f"{safe(wo)}.json").read_text())
        except (OSError, ValueError):
            continue
        pending = [n for n, v in (rec.get("reviewers") or {}).items() if v == "pending"]
        if pending and rec.get("requested"):
            names += [n for n in pending if n not in names]
            asked.append(rec["requested"])
    if not names:
        return _waits("review, no request recorded")
    first = min(asked, key=dt.datetime.fromisoformat)
    minutes = int((dt.datetime.fromisoformat(now()) - dt.datetime.fromisoformat(first)).total_seconds() // 60)
    since = f"{minutes} min" if minutes < 60 else f"{minutes // 60} h"
    owners = [f"{n}'s" for n in names]
    who = owners[0] if len(owners) == 1 else ", ".join(owners[:-1]) + " and " + owners[-1]
    return _waits(f"{who} review, asked {_stamp(first)} ({since})", first, names)
