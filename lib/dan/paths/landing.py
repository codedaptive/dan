"""Names shared by landing and session maintenance."""

PUBLISHED_FILE = "v55-published.jsonl"
RECEIPT_DIRS = ("validation/jin/", ".jin/")
RECEIPT_GLOBS = tuple(root + "**" for root in RECEIPT_DIRS)
WITHOUT_RECEIPTS = tuple(f":(exclude){glob}" for glob in RECEIPT_GLOBS)


def receipt_path(path: str) -> bool:
    """Whether path (relative to the repo root) is a receipt file: under validation/jin/ or .jin/ (SPEC v5.5 §11)."""
    # Root-anchored, as ccwuji's --receipts 'validation/jin/**' '.jin/**' are: a nested pkg/validation/jin/ is code.
    return path.startswith(RECEIPT_DIRS)
