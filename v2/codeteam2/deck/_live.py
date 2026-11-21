"""The live curses deck: refresh on the interval, motion frames between refreshes, keys as they come."""
import time

from ._follow_teams import _follow_teams
from ._refresh import _refresh

# Longest wait for a key: bounds how late a keypress is handled while the next refresh is not yet due.
POLL_S = 0.2


def _next_filter(snap, current):
    """The team filter after `current`: None (all teams), then each team in turn, then None again."""
    names = [None] + [t.get("name") for t in snap.get("teams") or []]
    return names[(names.index(current) + 1) % len(names)] if current in names else None


def _handle(key, ui, snap, scanner):
    """Apply one key to the UI state (cursor, expanded, all_agents, team_filter); True when the key quits."""
    import curses
    from . import render
    ids = [sid for sid, _, _ in render.visible(snap, ui["team_filter"])]
    if key == ord("q"):
        return True
    if key in (curses.KEY_UP, ord("k")):
        ui["cursor"] = max(ui["cursor"] - 1, 0)
    elif key in (curses.KEY_DOWN, ord("j")):
        ui["cursor"] = min(ui["cursor"] + 1, max(len(ids) - 1, 0))
    elif key in (10, 13, curses.KEY_ENTER) and ids:
        ui["expanded"] ^= {ids[min(ui["cursor"], len(ids) - 1)]}
    elif key == ord("a"):
        ui["all_agents"] = not ui["all_agents"]
    elif key == ord("t"):
        ui["team_filter"], ui["cursor"] = _next_filter(snap, ui["team_filter"]), 0
    elif key == ord("d"):
        scanner.scan_now()
    return False


def _max_ids(snap: dict) -> dict:
    return {t["name"]: m["max_id"] for t in snap.get("teams") or []
            if (m := t.get("messages")) and m.get("max_id") is not None}


def _render_live(stdscr, snap: dict, alerts: list, ui: dict, state, now: float) -> list:
    """Layout happens only on a refresh or key; keep the tagged cells for the cheap frame path."""
    from . import motion, render
    height, width = stdscr.getmaxyx()
    if state is None:
        render.draw(stdscr, render.render(snap, width, height=height, alert_log=alerts, **ui))
        return []
    flash = {key for key, until in state.flash_until.items() if now < until}
    rows = render.render(snap, width, height=height, alert_log=alerts, motion=True, flash=flash, **ui)
    tagged = motion.cells(rows)
    state.retarget(tagged)
    render.draw(stdscr, motion.frame(rows, now, state))
    return tagged


def _draw_frame(stdscr, tagged: list, now: float, state, attrs: dict) -> None:
    """Do not erase: each update is one changed overlay cell, clipped like render._placements."""
    from . import motion
    height, width = stdscr.getmaxyx()
    for y, x, text, colour in motion.frame_cells(tagged, now, state):
        if y >= height or x >= width - (y == height - 1):
            continue
        attr = 0
        for word in (colour or "").split():
            attr |= attrs[word]
        stdscr.addstr(y, x, text, attr)
    stdscr.refresh()


def _live(stdscr, names, interval, thresholds, motion_on):
    import curses
    from . import collect, model, motion, render
    cache, alert_log = collect.Cache(), model.AlertLog()
    scanner = collect.DiskScanner({})
    ui = {"cursor": 0, "expanded": set(), "all_agents": False, "team_filter": None}
    state = motion.State() if motion_on else None
    attrs = render._colour_attrs(curses) if motion_on else {}
    frame_step = 1 / motion.FPS if motion_on else float("inf")
    tagged, frame_due = [], float("inf")
    curses.curs_set(0)
    (snap, alerts), due, redraw = ({}, []), 0.0, True
    while True:
        if time.time() >= due:
            previous = _max_ids(snap)
            snap, alerts = _refresh(collect, names, cache, thresholds, alert_log, (snap, alerts),
                                     scanner.result())
            _follow_teams(scanner, snap)
            if state is not None:
                state.arrived(snap, previous, time.time())
            due, redraw = time.time() + interval, True
        now = time.time()
        if redraw:
            tagged = _render_live(stdscr, snap, alerts, ui, state, now)
            frame_due = now + frame_step
        elif now >= frame_due:
            _draw_frame(stdscr, tagged, now, state, attrs)
            frame_due = now + frame_step
        stdscr.timeout(int(max(min(due - time.time(), frame_due - time.time(), POLL_S), 0.01) * 1000))
        key = stdscr.getch()
        redraw = key != -1
        if redraw and _handle(key, ui, snap, scanner):
            return
