from __future__ import annotations


def revision_key(revisions: dict[str, str]) -> str:
    """The affected-input key of the producer revisions, the value ccwko's --revision takes (SPEC v5.5 §17A step 9)."""
    return ",".join(f"{producer}={commit}" for producer, commit in sorted(revisions.items()))
