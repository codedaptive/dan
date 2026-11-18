"""Markdown tables of one team's counts (the dict team_counts returns): Orc<->Designer messages, coordinator<->lead
traffic, main-session tokens and subagent tokens, under a header stamped with the window in UTC."""
from datetime import timezone

_TOKENS = ("input", "output", "cache_read", "cache_write")


def render_tables(counts: dict) -> str:
    start, end = (moment.astimezone(timezone.utc).isoformat() for moment in counts["window"])
    sessions = counts["sessions"]
    return "\n\n".join([
        f"# Status counts, {start} to {end}",
        _messages(counts["messages"]),
        _leads(sessions),
        _session_tokens(sessions),
        _subagent_tokens(sessions),
    ]) + "\n"


def _messages(messages: dict) -> str:
    store, logs = messages["store"], messages["logs"]
    return _table("Orc <-> Designer messages", ["Direction", "Store", "Channel logs"], [
        ["Orc -> Designer", store["orc_to_designer"], logs["orc_to_designer"]],
        ["Designer -> Orc", store["designer_to_orc"], logs["designer_to_orc"]],
    ])


def _leads(sessions: list[dict]) -> str:
    keys = ("briefs", "handbacks", "rework")
    rows = [[session["label"], *(session["lead"][key] for key in keys)]
            for session in sessions if any(session["lead"][key] for key in keys)]
    return _table("Coordinator <-> lead", ["Session", "Briefs", "Hand-backs", "Rework"], _with_total(rows, 1))


def _session_tokens(sessions: list[dict]) -> str:
    keys = (*_TOKENS, "calls")
    rows = [[session["label"], *(session["tokens"][key] for key in keys)] for session in sessions]
    return _table("Main-session tokens", ["Session", "Input", "Output", "Cache read", "Cache write", "Calls"],
                  _with_total(rows, 1))


def _subagent_tokens(sessions: list[dict]) -> str:
    rows = [[session["label"], agent_type, entry["count"], *(entry["tokens"][key] for key in _TOKENS)]
            for session in sessions for agent_type, entry in sorted(session["subagents"].items())]
    return _table("Subagent tokens", ["Parent session", "Agent type", "Count", "Input", "Output", "Cache read",
                                      "Cache write"], _with_total(rows, 2))


def _with_total(rows: list[list], labels: int) -> list[list]:
    """Appends a Total row summing every column after the first `labels` text columns."""
    if not rows:
        return rows
    sums = [sum(row[column] for row in rows) for column in range(labels, len(rows[0]))]
    return [*rows, ["Total", *[""] * (labels - 1), *sums]]


def _table(title: str, header: list[str], rows: list[list]) -> str:
    lines = [f"## {title}", "", _line(header), _line(["---"] * len(header))]
    lines += [_line([f"{cell:,}" if isinstance(cell, int) else cell for cell in row]) for row in rows]
    return "\n".join(lines)


def _line(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"
