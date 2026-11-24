"""The milestone summary of a team's task lists (STEP-tasklists C.2)."""
from collections import Counter
from typing import Any

from .milestone_tag import milestone_tag


def summary(lists: dict[str, list[dict[str, Any]]], now: float, stale_h: float) -> list[str]:
    """One line per milestone tag over every list, sorted by tag number:
    "M2: 1 open, 2 in progress, 1 done, 1 stalled". Stalled: in progress, unchanged for over `stale_h` hours."""
    counts: dict[str, Counter] = {}
    for tasks in lists.values():
        for task in tasks:
            tag = milestone_tag(task["subject"])
            if tag is None:
                continue
            c = counts.setdefault(tag, Counter())
            c[task["status"]] += 1
            if task["status"] == "in_progress" and now - task["mtime"] > stale_h * 3600:
                c["stalled"] += 1
    return [f"{tag}: {c['pending']} open, {c['in_progress']} in progress, {c['completed']} done, "
            f"{c['stalled']} stalled" for tag, c in sorted(counts.items(), key=lambda kv: int(kv[0][1:]))]
