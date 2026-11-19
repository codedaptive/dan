"""codeteam-check-team's rows for the test records git must ignore at a worktree's top.

Two names are probed: `.test-record-x.json` stands for the zone tool's records (`.test-record-<hex>.json`), and
`.test-record-preflight-plan.jsonl` is preflight-lookup's plan record, which G1's plan-check reads. Either one
tracked or shown as untracked would ride into a commit.

Standalone: codeteam-check-team loads this file by path, so it reads nothing of bin/codeteam's namespace.
"""
from __future__ import annotations

host: object  # this file is not in this folder's FILES and reads no host

from collections.abc import Callable

_HINT = "add /.test-record-* to the repo's info/exclude"


def record_ignore_checks(ignored: Callable[[str], bool]) -> list[tuple[bool, str, str]]:
    """One (ok, what, hint) row per record name for check-team's say; ignored(name) says whether git ignores that
    top-level name."""
    return [
        (bool(ignored(".test-record-x.json")), ".test-record-* (zone-tool records) ignored by git", _HINT),
        (bool(ignored(".test-record-preflight-plan.jsonl")),
         ".test-record-preflight-plan.jsonl (preflight-lookup's plan record) ignored by git", _HINT),
    ]
