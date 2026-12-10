from __future__ import annotations

host: object  # set by bind in this folder's __init__.py; this file reads none of it


def receipt_path(path: str) -> bool:
    """Whether path is under validation/jin/ or .jin/ at the repository top (SPEC v5.5 §18 step 3); a nested path is
    code."""
    # plan_findings gives these no unplanned-file row: plan_walls judges them, against land's G1 walls verdict.
    return path.startswith(("validation/jin/", ".jin/"))
