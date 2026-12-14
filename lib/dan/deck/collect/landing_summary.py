"""landing_summary: a team's landing queue, its review waits and holds, and its last promote, from land's records."""
from dan.timefmt.epoch import epoch as _epoch

from .entry_wos import entry_wos


def _known(times):
    return [t for t in times if t is not None]


def _held(entry):
    """land's hold: {by, at, because}, or `true` in entries held before holds carried a reason."""
    return isinstance(entry.get("hold"), dict) or bool(entry.get("hold"))


def _pending(rec):
    """Whether a review record still has a "pending" reviewer; "reviewers" that is not a mapping has none."""
    reviewers = rec.get("reviewers")
    return isinstance(reviewers, dict) and "pending" in reviewers.values()


def _asked(entry, reviews):
    """The earliest request time of the entry's wos whose review record still has a "pending" reviewer, or None when
    none has: land's "waits: <Name>'s review" state."""
    records = [rec for rec in map(reviews.get, entry["wos"]) if isinstance(rec, dict)]
    return min(_known(_epoch(rec.get("requested")) for rec in records if _pending(rec)), default=None)


def landing_summary(entries, reviews, landed_rows, published_rows, running, now) -> dict:
    """{"review_waiting", "review_oldest_s", "held", "promoted_age_s"}. entries are the queue's entries, reviews maps a
    wo to its review record, landed_rows and published_rows are landed.log's and v55-published.jsonl's rows, running
    is the wos of the team's integration batch running now. An entry whose "wos" is not a list of strings is damaged and
    skipped: neither held nor waiting. An entry not held, not running and with review "pending" waits for review
    when a pending reviewer of one of its wos was asked. The ages are seconds before now: of the oldest such
    request, and of the newest promote (a landed row with a "promote" key) or publish."""
    entries = [e for e in entries if entry_wos(e) is not None]
    waiting = [e for e in entries if not _held(e) and not running & set(e["wos"]) and e.get("review") == "pending"]
    asked = _known(_asked(e, reviews) for e in waiting)
    newest = max(_known(_epoch(r.get("time")) for r in [*(r for r in landed_rows if "promote" in r), *published_rows]),
                 default=None)
    return {"review_waiting": len(asked), "review_oldest_s": now - min(asked) if asked else None,
            "held": sum(map(_held, entries)), "promoted_age_s": None if newest is None else now - newest}
