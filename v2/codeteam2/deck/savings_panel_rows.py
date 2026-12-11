"""The rows of the deck's `tokens saved (upper bound)` panel: per day a header, then one row per team with its total
and each tool's saving."""
import math

# (label, caption) in the order the row prints them; the caption widths line the values up under each other.
_TOOLS = (("ts", "   ts "), ("cctao", "  cctao "), ("ccwuji", " ccwuji "))


def _tok(x) -> str:
    """A token count: "1.2k" from 1000 up, else whole tokens. Rounding is half-up on integers so the web panel
    (savingsPanel.js) prints the same text below 2**53 (above it JS has lost digits, or "?" at Infinity); "?" for
    anything but a finite number. An int is rounded with integer arithmetic only, so one of any size neither
    overflows a float nor loses digits to one."""
    if isinstance(x, int) and not isinstance(x, bool):
        a = abs(x)
        magnitude = _thousands((a + 50) // 100) if a >= 1000 else str(a)
    elif isinstance(x, float) and math.isfinite(x):
        a = abs(x)
        magnitude = _thousands(math.floor(a / 100 + 0.5)) if a >= 1000 else str(math.floor(a + 0.5))
    else:
        return "?"
    return "-" + magnitude if x < 0 and magnitude != "0" else magnitude


def _thousands(tenths: int) -> str:
    """tenths of a thousand as "<whole>.<tenth>k"."""
    return f"{tenths // 10}.{tenths % 10}k"


def _cut(row, width):
    """The row whole when it fits, else its first width - 1 cells and a closing "…"."""
    if sum(len(text) for text, _ in row) <= width:
        return row
    out, room = [], max(0, width - 1)
    for text, colour in row:
        if room <= 0:
            break
        out.append((text[:room], colour))
        room -= len(out[-1][0])
    return out + [("…", None)] if width > 0 else []


def _team_row(team: dict) -> list[tuple[str, str | None]]:
    name = str(team.get("team") or "?")
    name = name if len(name) <= 12 else name[:11] + "…"
    total = team.get("total")
    tools = team.get("tools") if isinstance(team.get("tools"), dict) else {}
    below = _tok(total) != "?" and total < 0
    row = [("  " + name.ljust(12), None), (" " + _tok(total).rjust(7), "salmon" if below else "green")]
    for label, caption in _TOOLS:
        row += [(caption, "dim"), ((_tok(tools[label]) if label in tools else "-").rjust(6), None)]
    return row


def savings_panel_rows(days, width: int) -> list[list[tuple[str, str | None]]]:
    """For each day in order, a bold day row, then per team its name (cut to 12 cells), its total (green when
    >= 0, salmon below) and the ts, cctao and ccwuji savings ("-" for a tool with no line that day); every row cut to
    width. [] when days is not a non-empty list. Plain segment lists: render/_left.py imports this, so it cannot
    import render."""
    if not isinstance(days, list):
        return []
    rows = []
    for day in days:
        rows.append(_cut([(str(day.get("day") or "?"), "bold")], width))
        rows += [_cut(_team_row(t), width) for t in day.get("teams") or []]
    return rows
