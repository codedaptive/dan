"""waiting_reviews: the patrol's lines for Stage 3 reviews asked for long ago and still not answered."""
from dan.patrol.review_waits import REVIEW_WAIT_H, review_waits


def waiting_reviews(files, land_dir, now, manifest, hours=REVIEW_WAIT_H) -> list[str]:
    """Branch flow v5.4 (Bob, Q-53 (a), creator #3848: tessera's Kong never acted on review request #6931 and nobody
    noticed). One line per reviewer with Stage 3 reviews waiting over `hours`, every patrol round, riding along with
    the orchestrator's next prompt; the reviewer itself gets a REQUEST (scheduler/runtime_patrol.py)."""
    return [r["line"] for r in review_waits(files, land_dir, now, manifest, hours)]
