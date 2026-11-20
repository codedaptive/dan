"""The milestone rows of a deck team box: a done count, then one row per milestone task in the team's order."""

# Each status's glyph and colour; any status not listed shows as ("?", "amber").
_MARKS = {"completed": ("✓", "green"), "in_progress": ("◐", "amber"), "pending": ("○", "dim")}


def milestone_rows(t: dict, width: int) -> list[list[tuple[str, str | None]]]:
    """[] when the team has no "milestones" or an empty list. Else a dim header "milestones  <done>/<total> done"
    (done counts status "completed"), then per task its glyph and colour and the subject, cut to fit width with a
    closing "…". Plain segment lists: render.py imports this, so it cannot import render."""
    tasks = t.get("milestones") or []
    if not tasks:
        return []
    done = sum(task.get("status") == "completed" for task in tasks)
    rows = [[("milestones", "dim"), (f"  {done}/{len(tasks)} done", "dim")]]
    for task in tasks:
        glyph, colour = _MARKS.get(task.get("status"), ("?", "amber"))
        subject = str(task.get("subject") or "")
        if 2 + len(subject) > width:
            subject = subject[:max(0, width - 3)] + "…"
        rows.append([(glyph + " ", colour), (subject, None)])
    return rows
