"""cmd_docs_review_count: the docs reviews' verdicts, counted from land/docs-review.jsonl; it writes nothing."""
from __future__ import annotations

host: object


def cmd_docs_review_count(team: Team, a: object) -> None:
    """Print `docs-review N: GOOD g, FIX f`, or `no docs reviews` when no row has either verdict; blank or
    unparseable lines are skipped."""
    path = team.root / "land" / "docs-review.jsonl"
    counts = {"GOOD": 0, "FIX": 0}
    for line in path.read_text().splitlines() if path.exists() else []:
        try:
            verdict = host.json.loads(line).get("verdict")
        except (ValueError, AttributeError):
            continue
        if verdict in counts:
            counts[verdict] += 1
    total = counts["GOOD"] + counts["FIX"]
    print(f"docs-review {total}: GOOD {counts['GOOD']}, FIX {counts['FIX']}" if total else "no docs reviews")
