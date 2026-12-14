"""The rows of the deck's milestones panel: a block per team carrying milestones or task-list lines, whether the team
is up, down or halted."""

# Each status's glyph and colour; any status not listed shows as ("?", "amber").
_MARKS = {"completed": ("✓", "green"), "in_progress": ("◐", "amber"), "pending": ("○", "dim")}


def milestones_panel_rows(teams: list[dict], width: int) -> list[list[tuple[str, str | None]]]:
    """For each team, in the given order, whose "milestones" is a non-empty list or that has a "task_lists" key: a
    header of the team's name (bold), with milestones a dim "  <done>/<total> done" (done counts status "completed"),
    and when task_lists is "?" (unreadable) an amber "  lists ?"; then per task its glyph and colour and the subject,
    cut to fit width with a closing "…"; then each task-list summary line dim and each exception line amber, verbatim,
    cut to width likewise. [] when no team has a block. Plain segment lists: render/_milestones.py imports this, so it
    cannot import render."""
    rows = []
    for t in teams:
        tasks = t.get("milestones") or []
        if not tasks and "task_lists" not in t:
            continue
        lists = t.get("task_lists")
        header = [(t.get("name") or "?", "bold")]
        if tasks:
            done = sum(task.get("status") == "completed" for task in tasks)
            header.append((f"  {done}/{len(tasks)} done", "dim"))
        if lists == "?":
            header.append(("  lists ?", "amber"))
        rows.append(header)
        for task in tasks:
            glyph, colour = _MARKS.get(task.get("status"), ("?", "amber"))
            subject = str(task.get("subject") or "")
            if 2 + len(subject) > width:
                subject = subject[:max(0, width - 3)] + "…"
            rows.append([(glyph + " ", colour), (subject, None)])
        rows.extend(_list_rows(lists, width))
    return rows


def _list_rows(lists: dict | str | None, width: int) -> list[list[tuple[str, str]]]:
    """The summary lines dim then the exception lines amber, one row each; none when the lists are absent or "?"."""
    if not isinstance(lists, dict):
        return []
    lines = ([(line, "dim") for line in lists.get("summary", [])]
             + [(line, "amber") for line in lists.get("exceptions", [])])
    return [[(line if len(line) <= width else line[:width - 1] + "…", colour)] for line, colour in lines]
