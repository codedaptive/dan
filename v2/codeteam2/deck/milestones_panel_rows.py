"""The rows of the deck's milestones panel: a block per team carrying milestones, whether the team is up, down or
halted."""

# Each status's glyph and colour; any status not listed shows as ("?", "amber").
_MARKS = {"completed": ("✓", "green"), "in_progress": ("◐", "amber"), "pending": ("○", "dim")}


def milestones_panel_rows(teams: list[dict], width: int) -> list[list[tuple[str, str | None]]]:
    """For each team, in the given order, whose "milestones" is a non-empty list: a header of the team's name (bold)
    and a dim "  <done>/<total> done" (done counts status "completed"), then per task its glyph and colour and the
    subject, cut to fit width with a closing "…". [] when no team has one. Plain segment lists: render/_milestones.py
    imports this, so it cannot import render."""
    rows = []
    for t in teams:
        tasks = t.get("milestones") or []
        if not tasks:
            continue
        done = sum(task.get("status") == "completed" for task in tasks)
        rows.append([(t.get("name") or "?", "bold"), (f"  {done}/{len(tasks)} done", "dim")])
        for task in tasks:
            glyph, colour = _MARKS.get(task.get("status"), ("?", "amber"))
            subject = str(task.get("subject") or "")
            if 2 + len(subject) > width:
                subject = subject[:max(0, width - 3)] + "…"
            rows.append([(glyph + " ", colour), (subject, None)])
    return rows
