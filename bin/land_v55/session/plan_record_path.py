from __future__ import annotations

host: object  # set by bind in this folder's __init__.py; this file reads none of it


def plan_record_path(tree: str) -> str:
    """Where `codeteam preflight-lookup` appends the planned file sets of tree, one JSON line per lookup."""
    # The `.test-record` prefix puts the file under the ignore patterns test records use; the `.jsonl` ending keeps
    # it out of zone-tool's and G7's `.test-record*.json` globs, which read only test records.
    return f"{tree}/.test-record-preflight-plan.jsonl"
