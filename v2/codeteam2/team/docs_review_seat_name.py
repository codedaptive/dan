def docs_review_seat_name(m: dict | None) -> str:
    return (m or {}).get("seats", {}).get("docs_review") or "docs-review"
