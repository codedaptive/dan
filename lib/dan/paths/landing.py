"""Names shared by landing and session maintenance."""

PUBLISHED_FILE = "v55-published.jsonl"


def receipt_path(path: str) -> bool:
    """Whether path (relative to the repo root) is a receipt file: under validation/jin/ or .jin/ (SPEC v5.5 §11)."""
    # Root-anchored, as ccwuji's --receipts 'validation/jin/**' '.jin/**' are: a nested pkg/validation/jin/ is code.
    return path.startswith(("validation/jin/", ".jin/"))
