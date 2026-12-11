from __future__ import annotations


def receipts_file_set(before: dict[str, bytes], after: dict[str, bytes]) -> dict[str, bytes | None]:
    """The receipts file set from two receipt_files captures (SPEC-tatertot-stage5 §2, "A receipts file set"): each
    path new or changed in after with its content, and each path gone from after with None."""
    changed = {path: content for path, content in after.items() if before.get(path) != content}
    return {**changed, **{path: None for path in before if path not in after}}
