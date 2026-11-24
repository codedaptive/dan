"""The exception lines of a team's task lists, by STEP-tasklists C.1's six fixed rules."""
import re
from collections import defaultdict
from typing import Any

from .milestone_tag import milestone_tag

Task = dict[str, Any]

LISTS = "LISTS: "     # the prefix of every exception line; the patrol keeps these lines from waking
_DONE = "completed"
_BOB = re.compile(r"\bBob\b")
_CITE = re.compile(r"\b[RDS]-\d+\b")
# Bob quoted: `Bob: "...`, `Bob "...`, or a dated `Bob, 2026-11-18: ...`.
_QUOTE = re.compile(r'\bBob(?::\s*["“]|\s+["“]|,\s*\d{4}-\d{2}-\d{2})')


def exceptions(lists: dict[str, list[Task]], milestones: str, now: float, stale_h: float,
               milestone_h: float) -> list[str]:
    """One "LISTS: " line per exception, [] when there is none. `lists` maps a list id to its tasks;
    `milestones` is the milestone list's id; `now` is epoch seconds; thresholds are hours."""
    lines = []
    for name in sorted(lists):
        by_id = {t["id"]: t for t in lists[name]}
        for task in sorted(lists[name], key=lambda t: (len(t["id"]), t["id"])):
            lines += _task_lines(f"{name}#{task['id']}", task, by_id, now, stale_h)
    lines += _milestone_lines(lists, milestones, now, milestone_h)
    return [LISTS + line for line in lines]


def _task_lines(ref: str, task: Task, by_id: dict[str, Task], now: float, stale_h: float) -> list[str]:
    """Rules 1-3 and 6: stale, blocked, waiting on Bob (an open task whose subject names Bob), the start of a
    register."""
    subject = task["subject"]
    out = []
    if task["status"] == "in_progress" and now - task["mtime"] > stale_h * 3600:
        out.append(f"{ref} in progress, unchanged for over {stale_h:g} h: {subject}")
    if task["status"] != _DONE:
        # A blocker not in the same list is "missing": Claude Code's blockedBy names ids of its own list.
        blockers = [f"#{b} ({by_id.get(b, {}).get('status', 'missing')})" for b in task["blockedBy"]
                    if by_id.get(b, {}).get("status") != _DONE]
        if blockers:
            out.append(f"{ref} blocked by {', '.join(blockers)}: {subject}")
        if _BOB.search(subject):
            out.append(f"{ref} waits on Bob: {subject}")
    text = f"{subject}\n{task['description']}"
    cites = list(dict.fromkeys(_CITE.findall(text)))
    if cites:
        out.append(f"{ref} cites {', '.join(cites)}: {subject}")
    elif _QUOTE.search(text):
        out.append(f"{ref} quotes Bob: {subject}")
    return out


def _tagged(lists: dict[str, list[Task]]) -> dict[str, list[tuple[str, Task]]]:
    tags = defaultdict(list)
    for name, tasks in lists.items():
        for task in tasks:
            tag = milestone_tag(task["subject"])
            if tag is not None:
                tags[tag].append((name, task))
    return tags


def _milestone_lines(lists: dict[str, list[Task]], milestones: str, now: float, milestone_h: float) -> list[str]:
    """Rules 4 and 5, per tag of the milestone list: the lists disagree; a current milestone has no open task,
    or none changed within `milestone_h` hours."""
    marks = _tagged({milestones: lists.get(milestones, [])})
    lanes = _tagged({name: tasks for name, tasks in lists.items() if name != milestones})
    out = []
    for tag in sorted(marks, key=lambda t: int(t[1:])):
        statuses = {t["status"] for _, t in marks[tag]}
        tasks = lanes.get(tag, [])
        open_refs = sorted(f"{name}#{t['id']}" for name, t in tasks if t["status"] != _DONE)
        if statuses == {_DONE}:
            if open_refs:
                out.append(f"{tag} done in {milestones} but open in {', '.join(open_refs)}")
        elif tasks and not open_refs:
            out.append(f"{tag} open in {milestones} but done in {', '.join(sorted({name for name, _ in tasks}))}")
        elif "in_progress" in statuses:
            if not tasks:
                out.append(f"{tag} in progress in {milestones} with no open task")
            elif all(now - t["mtime"] > milestone_h * 3600 for _, t in tasks):
                out.append(f"{tag} in progress, no task changed in {milestone_h:g} h")
    return out
