"""waiting_reviews: Stage 3 reviews asked for long ago and still not answered."""
import json
from pathlib import Path

REVIEW_WAIT_H = 2       # a Stage 3 review asked for this long ago and still not answered (Bob, Q-53 (a), #3848)


def waiting_reviews(land_dir, now, hours=REVIEW_WAIT_H):
    """Branch flow v5.4 (Bob, Q-53 (a), creator #3848: tessera's Kong never acted on review request #6931 and nobody
    noticed). One line per Stage 3 review in land/reviews/ still pending, asked for more than `hours` ago. The
    orchestrator is told; nothing is sent again. A new request rewrites `requested`, so its line is new once."""
    import datetime as dt
    out = []
    for f in sorted(Path(land_dir, "reviews").glob("*.json")):
        try:
            row = json.loads(f.read_text())
            if row.get("stage") != 3 or row.get("state") != "pending" or not row.get("requested"):
                continue
            asked = dt.datetime.fromisoformat(row["requested"]).timestamp()
        except (OSError, ValueError, TypeError, AttributeError):
            continue
        if now - asked < hours * 3600:
            continue
        who = sorted(n for n, r in (row.get("reviewers") or {}).items() if r == "pending")
        if not who:
            continue
        out.append(f"{row.get('zone', '?')}: REVIEW WAITING {row.get('wo', f.stem)}, asked of {', '.join(who)} at "
                   f"{row['requested']} and not answered for over {hours} h. Find out why; codeteam does not ask again.")
    return out
