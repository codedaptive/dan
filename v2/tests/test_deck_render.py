"""Tests for codeteam2.deck.render: the screen drawn from a fixture snapshot, its boxes (FLEET, team, halted, focus,
agents, log, DISK, ALERTS, BUILDS), the layout and space budget at every width and height, draw's placements, and
the golden screen at 120 columns (deck_golden_120.txt).

The facts one screen row shows are the rows of the screen tables (the *_cases functions), and the BUILDS body rows
_builds gives are the rows of builds_cases(); each row is a deck_support.case, checked and reported on its own. The
snapshots are hand-built fixtures; nothing here reads a team or a terminal.
"""
import copy
import datetime as dt
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import (NOW, RUNNER_KEYS, STRESS_HOLDS, STRESS_PARTS, STRESS_TEAM, RenderCase,  # noqa: E402
                          a_session, a_team, case, chain, colour_at, colour_of, find_box, has, queue_class,
                          render_agent, render_class, render_job, render_messages, render_queue, render_runner,
                          render_session, render_snapshot, row_text, set_flags, set_mail, set_session, set_team,
                          set_volume, stress_name, stress_snapshot)


def render_empty_queue():
    """read_queue's shape with nothing in it: no jobs, no waits, no broken jobs, no unreadable file, and no runner."""
    runner = {key: None for key in RUNNER_KEYS} | {"state": "none"}
    return {"state": "ok", "unknown": 0, "runner": runner,
            "classes": [render_class(name, 1) for name in ("full", "post", "pre", "dev")]}


def hhmm(ts, secs=False):
    return dt.datetime.fromtimestamp(ts).astimezone().strftime("%H:%M:%S" if secs else "%H:%M")


def broken_boxes(texts):
    """Every box fault: a top corner with no right corner, a side row whose ends are not `│`, a box that never
    closes, or corners that do not pair up."""
    faults = []
    for y, line in enumerate(texts):
        for x0, char in enumerate(line):
            if char != "╭":
                continue
            x1 = line.find("╮", x0)
            if x1 < 0:
                faults.append(f"row {y}: no ╮ after column {x0}: {line!r}")
                continue
            for yy in range(y + 1, len(texts)):
                row = texts[yy].ljust(x1 + 1)
                if row[x0] == "╰" and row[x1] == "╯" and set(row[x0 + 1:x1]) == {"─"}:
                    break
                if row[x0] != "│" or row[x1] != "│":
                    faults.append(f"row {yy}: the box from row {y} needs │ at {x0} and {x1}: {texts[yy]!r}")
                    break
            else:
                faults.append(f"the box at row {y} column {x0} never closes")
    counts = {corner: sum(t.count(corner) for t in texts) for corner in "╭╮╰╯"}
    if len(set(counts.values())) > 1:
        faults.append(f"corners do not pair up: {counts}")
    return faults


def tall_snapshot():
    """render_snapshot plus delta, an up team with 30 sessions (Coord-d00..Coord-d29, the last visible ones), and 60
    more queued dev jobs: taller than any screen, so pinning has to scroll and the job strip has to be cut."""
    snap = render_snapshot()
    sessions = [render_session("delta", f"d{n:02d}", f"Coord-d{n:02d}", "lane") for n in range(30)]
    snap["teams"].append({"name": "delta", "manifest": "/m/delta.toml", "home": "/t/delta/team", "root": "/t/delta",
                          "state": "up", "heartbeat_age_s": 3, "cap": 4, "running": 30, "lanes_running": 2,
                          "mail_waiting": 0, "msgs_last_hour": 3, "free_gb": 300.0, "messages": render_messages(),
                          "disk": None, "sessions": sessions})
    queue_class(snap["builds"]["queue"], "dev")["queued"] += [
        render_job(f"d-x{n}", "dev", "queued", position=n + 3, waiting_s=10) for n in range(60)]
    return snap


DAY = "23h59m"
# One session per badge, first-that-applies order; Lane01 has every flag set. Names are 20 cells, distinct in their
# first 11 (what a name column at its floor of 12 keeps before the `…`).
STRESS_BADGES = {1: "child done", 2: "blocked", 3: "held 123", 4: "typing", 5: "api error", 6: f"✉123 {DAY}",
                 7: f"exit {DAY}"}
STRESS_STATE = {1: "■ blocked", 2: "■ blocked", 3: "● working", 4: "● working", 5: "○ idle", 6: "● working",
                7: "○ idle"}


# Every BUILD_PARTS, in no BUILD_PARTS order, 4-digit sizes: about 110 cells together, wider than any body, while
# the widest item (`node_modules 2345.6G`, 20 cells) still fits the 30-column body (26) less its 2-cell indent.
WRAP_PARTS = {"cargo-target": 345.6, "target": 1234.5, ".build": 7.8, "node_modules": 2345.6, ".codegraph": 56.7,
              "scratchpad": 123.4}
BUILD_PARTS = tuple(WRAP_PARTS)
_WORKTREE_ROW = re.compile(r"^  (?P<tail>\S+) (?P<size>\d+\.\dG)(?P<rest>.*)$")
_PART_ITEM = re.compile(r"(\S+) (\d+\.\dG)")


def disk_blocks(bodies):
    """{path tail: (size, ["<part> <size>", ...])} for each DISK worktree row: the parts on its own row, then on the
    continuation rows right under it (indented, starting with a build part). Any other row ends the block, so a part
    cut mid-field or shown under another worktree is missing from its block."""
    blocks, current = {}, None
    for body in bodies:
        lead = _PART_ITEM.match(body.lstrip())
        if current is not None and body.startswith("  ") and lead and lead[1] in BUILD_PARTS:
            current += [" ".join(item) for item in _PART_ITEM.findall(body)]
            continue
        row = _WORKTREE_ROW.match(body)
        if row and row["tail"] not in BUILD_PARTS:
            current = [" ".join(item) for item in _PART_ITEM.findall(row["rest"])]
            blocks[row["tail"]] = (row["size"], current)
        else:
            current = None
    return blocks


# The left column at 120 columns is width - 54; the right one starts after a one-column gap.
LEFT_120 = 66
GOLDEN = Path(__file__).resolve().parent / "deck_golden_120.txt"
KEY_LINE = "↑↓ j k move   ⏎ expand   a all agents   t team   d disk now   q quit"
CURSOR = {"Orc-Alpha": 0, "Coord-a": 1, "Coord-b": 2, "Kong": 3}


A3, B1 = "alpha · 3 sessions", "beta · 1 session"
FLEET3, BUILDS, LOG = "FLEET · 3 teams", "BUILDS · queue", "log · alpha"
MODEL_WORDS = ("Opus", "Sonnet", "opus", "sonnet", "high", "max", "◆", "◇", "cache", "warm", "cold")
WARM = {"state": "held", "worktree": "/t/alpha/wt2", "elapsed_s": 100}
LARGEST = {"path": "/t/alpha/wt", "part": "cargo-target", "size_gb": 12.0}


def focus(name, model="Opus 5.5"):
    return f"{model} · {name}"


def set_status(name, status):
    """name's herdr status, not between turns."""
    return chain(set_flags(name, between_turns=False),
                 lambda snap: a_session(snap, name)["herdr"].update(status=status))


def no_agents(snap):
    for team in snap["teams"]:
        for session in team["sessions"]:
            session["agents"] = []


def set_queue(**fields):
    return lambda snap: snap["builds"]["queue"].update(fields)


def set_builds(queue, warms=()):
    return lambda snap: snap.update(builds={"queue": queue(), "warms": list(warms), "largest": [], "procs": {}})


def unknown_empty_queue():
    return {**render_empty_queue(), "state": "?"}


def header_cases():
    return [
        case("header counts and clock", None, 0,
             order=("CODETEAM DECK", "1 UP", "2 HALTED", "1 LANES WORKING", "▲ 2 ALERTS", hhmm(NOW)),
             colours=(("UP", "green bold"), ("HALTED", "salmon bold"), ("LANES", "blue bold"),
                      ("ALERTS", "amber bold"))),
        case("header team filter and source errors", None, 0, tweak=lambda snap: snap.update(errors=["ps failed"]),
             team_filter="alpha", order=(hhmm(NOW), "team alpha", "1 source errors"),
             colours=(("team alpha", "blue"), ("1 source errors", "salmon"))),
        case("legend", None, 1, order=("■ orc", "■ designer", "■ guard", "■ lane", "■ crew", "● working",
                                       "◐ between turns", "○ idle", "✓ done", "■ blocked"),
             colours=(("■ orc", "coral"), ("■ designer", "purple"), ("■ guard", "teal"), ("■ lane", "blue"),
                      ("■ crew", "dim"))),
        case("blank row under the legend", None, 2, regex=r"^\s*$"),
        case("every name at 80", None, None, width=80, cursor=1,
             has=("Orc-Alpha", "Coord-a", "Coord-b", "Kong", "agents · ")),
        *(case(f"{title} box at 80", title, width=80, cursor=1)
          for title in ("FLEET", A3, B1, "halted", focus("Coord-a"), BUILDS, LOG, "DISK", "ALERTS")),
        case("agents panel", None, None, cursor=1, all_agents=True, has=("agents · ",)),
        case("no agents, no agents panel", None, None, tweak=no_agents, cursor=1, all_agents=True,
             absent=("agents · ",)),
    ]


def fleet_cases():
    return [
        case("fleet cells", FLEET3, has=("● alpha", "1/2", "✉2", "7/h", "■ beta", "down", "loop off", "■ gamma",
                                         "halted", "✉3", "300G free", "all beating")),
        case("fleet all beating", FLEET3, 0, colours=(("all beating", "green"),)),
        case("fleet up and down cells", FLEET3, 1,
             colours=(("● alpha", "green"), ("alpha", "bold"), ("■ beta", "salmon"))),
        case("fleet halted cell", FLEET3, 2, colours=(("halted", "salmon"),)),
        case("fleet mail on a halted team", FLEET3, 3, colours=(("✉3", "amber"),)),
        case("fleet late loop", FLEET3, 0, tweak=set_team("alpha", heartbeat_age_s=90), absent=("all beating",),
             colours=(("alpha", "salmon", "loops"),)),
        case("fleet free under 50 GB", FLEET3, 0, tweak=set_volume(30.0), colours=(("30", "salmon"),)),
        case("fleet free unknown", FLEET3, 0, tweak=set_volume(None), regex=r"\?G? free"),
        case("fleet lanes over the cap", FLEET3, "3/2", tweak=set_team("alpha", lanes_running=3),
             colours=(("3/2", "salmon"),)),
        case("fleet up teams first", FLEET3, 1, order=("alpha", "beta", "gamma")),
        case("fleet by sessions running", FLEET3, 1, tweak=set_team("beta", state="up", running=5),
             order=("beta", "alpha", "gamma")),
        case("fleet title one team", "FLEET", 0, team_filter="alpha", has=("FLEET · 1 team ",), absent=("1 teams",)),
        case("fleet title three teams", "FLEET", 0, has=("FLEET · 3 teams ",)),
    ]


def team_cases():
    from codeteam2.deck.render import sparkline
    spark = sparkline(render_messages()["hourly"])
    badges = (("child done", chain(set_flags("Orc-Alpha", waiting_on_finished_child=True, typing=True),
                                   set_session("Orc-Alpha", draft_since=NOW - 5)),
               " child done ", "salmon bold", ("typing",)),
              ("held", chain(set_flags("Orc-Alpha", held=True),
                             set_mail("Orc-Alpha", waiting=2, held=2, oldest_waiting_s=300)),
               "held 2", "salmon", ("✉2",)),
              ("api error", chain(set_flags("Orc-Alpha", api_error=True),
                                  set_session("Orc-Alpha", api_error="overloaded", idle_exit_in_s=18000)),
               "api error", "amber", ("exit",)),
              ("mail", set_mail("Orc-Alpha", waiting=1, held=0, oldest_waiting_s=120), "✉1 2m", "amber", ()),
              ("exit", set_session("Orc-Alpha", idle_exit_in_s=18000), "exit 5h", "faint", ()))
    return [
        case("team title", A3, 0, order=(A3, "● up · loop 5s"), colours=(("● up", "green"),)),
        case("team not up", B1, 0, colours=(("down", "salmon", "session"),)),
        case("team late loop", A3, 0, tweak=set_team("alpha", heartbeat_age_s=90), coloured=("salmon",)),
        case("team unknown loop", A3, 0, tweak=set_team("alpha", heartbeat_age_s=None), has=("loop ?",)),
        case("team lanes mail cost", A3, 1, order=("1/2 lanes", "✉ 2", "$9.60 today"),
             colours=(("✉ 2", "amber"), ("$9.60", "coral"))),
        case("team unknown cost", B1, 1, regex=r"\$?\? today"),
        # The first count is zero, a faint dot; the second is the first bar.
        case("team sparkline", A3, 2, order=("24h ", spark, "7/h"), colours=((spark[1:], "blue"),)),
        case("team no messages", B1, 2, has=("24h ?",)),
        case("row between turns", A3, "Orc-Alpha", order=("◐", "Orc-Alpha", "10m", "42%", "$3.20"),
             colours=(("◐", "sky"),)),
        case("row blocked", A3, "Coord-a", order=("■", "Coord-a", "3m", "85%", "$3.20", "blocked"),
             colours=(("■", "salmon"), ("blocked", "salmon bold")), absent=("held",)),
        case("row idle", A3, "Coord-b", order=("○", "Coord-b", "1m", "60%", "$3.20", "typing"),
             colours=(("○", "dim"), ("typing", "amber")), absent=("api error", "exit")),
        case("row unknown state", B1, "Kong", colours=(("?", "amber"),)),
        *(case(f"row {status}", A3, "Orc-Alpha", tweak=set_status("Orc-Alpha", status), order=(glyph, "Orc-Alpha"),
               colours=((glyph, colour),))
          for status, glyph, colour in (("working", "●", "green"), ("done", "✓", "green"), ("absent", "·", "faint"))),
        *(case(f"badge {name}", A3, "Orc-Alpha", tweak=tweak, has=(badge,), colours=((badge, colours),),
               absent=absent) for name, tweak, badge, colours, absent in badges),
        case("cursor row", A3, "Coord-a", cursor=1, has=("▸",), colours=(("▸", "coral bold"), ("Coord-a", "bold"))),
        case("one cursor mark", A3, cursor=1, count=("▸", 1)),
        case("no cursor mark in another box", B1, cursor=1, count=("▸", 0)),
        *(case(f"no model on {name}'s row", box, name, absent=MODEL_WORDS)
          for box, name in ((A3, "Orc-Alpha"), (A3, "Coord-a"), (A3, "Coord-b"), (B1, "Kong"))),
        *(case(f"role colour of {name}", box, name, cursor=2, colours=((name, colour),),
               not_regex=r"\b(orc|lane|guard)\b")
          for box, name, colour in ((A3, "Orc-Alpha", "coral"), (A3, "Coord-a", "blue"), (B1, "Kong", "teal"))),
        case("crew role colour", A3, "Coord-b", tweak=set_session("Coord-b", role="builder"),
             colours=(("Coord-b", "dim"),)),
    ]


def halted_cases():
    return [
        case("halted title", "halted", 0, colours=(("halted", "dim bold"),)),
        case("halted down team", "halted", "beta", order=("■ beta", "down", "loop off never started"),
             colours=(("■", "salmon"),)),
        case("halted halted team", "halted", "gamma", order=("■ gamma", "halted", "loop off 2h14m", "✉ 3 waiting"),
             colours=(("✉ 3 waiting", "amber"),)),
        case("halted no up team", "halted", absent=("alpha",)),
    ]


def focus_cases():
    orc, lane, idle, kong = focus("Orc-Alpha"), focus("Coord-a"), focus("Coord-b", "Sonnet 4.6"), focus("Kong", "?")
    haiku = set_session("Orc-Alpha", model="claude-haiku-4-5-20251001")
    return [
        case("focus orc caption", orc, 0, cursor=0, order=("Orc-Alpha", "◐ between 10m"),
             colours=(("╭", "coral"), ("Opus 5.5", "coral bold"))),
        case("focus orc body", orc, cursor=0, has=("effort ▮▮▮▯▯ high", "flags none")),
        case("focus orc role", orc, "role orc", cursor=0, has=("role orc · alpha",),
             colours=(("orc", "coral", "role "),)),
        case("focus orc ctx", orc, "ctx", cursor=0, order=("ctx", "42%", "420k/1.0M", "⟲2")),
        case("focus orc cost", orc, "session", cursor=0, order=("$3.20 session", "$10.10 seat today")),
        case("focus orc cache", orc, "cache", cursor=0, order=("◆ warm", "20m left", "hit 90%"),
             colours=(("◆", "purple"),)),
        case("focus orc mail", orc, "mail", cursor=0, order=("✉ 0 waiting", "↓4 today", "oldest –")),
        case("focus blocked caption", lane, 0, cursor=1, has=("■ blocked 3m",)),
        case("focus blocked body", lane, cursor=1, has=("role lane · alpha",)),
        case("focus blocked ctx", lane, "ctx", cursor=1, has=("85%",)),
        case("focus held mail", lane, "mail", cursor=1, order=("✉ 2 waiting", "↓4 today", "oldest 5m", "held 2"),
             colours=(("held 2", "salmon bold"),)),
        case("focus blocked flags", lane, "flags", cursor=1, has=("blocked 3m",)),
        case("focus idle caption", idle, 0, cursor=2, has=("○ idle 1m",)),
        case("focus idle body", idle, cursor=2, has=("effort ▮▮▮▮▮ max", "◇ cold", "$10.10+ seat today", "⟲2+")),
        case("focus idle flags", idle, "flags", cursor=2, order=("typing", "api error", "exit 5h")),
        case("focus unknown effort", kong, cursor=3, has=("effort ▯▯▯▯▯ ?",)),
        case("focus unknown role", kong, "role guard", cursor=3, has=("role guard · beta",),
             colours=(("guard", "teal", "role "),)),
        case("focus unknown ctx", kong, "ctx", cursor=3, has=("?",)),
        case("focus unknown cost", kong, "session", cursor=3, has=("?",)),
        case("focus short model name", "haiku-4-5-20 · Orc-Alpha", tweak=haiku),
        case("no claude- prefix", None, None, tweak=haiku, absent=("claude-",)),
        case("not expanded, no detail", None, None, cursor=0, absent=("render.py",)),
        case("expanded with nothing recent", None, None, cursor=2, expanded={"alpha/b"}, has=("nothing recent",)),
        case("expanded away from the cursor", None, None, cursor=1, expanded={"alpha/orc"}, absent=("render.py",)),
    ]


def log_cases():
    beta_v1 = set_team("beta", state="v1")
    return [
        case("log title", LOG, 0, order=(LOG, "↓9", "held 2", "queued 2", "bcast 1"),
             colours=(("held 2", "salmon"),)),
        case("log message", LOG, "REQUEST", order=(hhmm(NOW - 60, secs=True), "Orc-Alpha", "→", "Coord-a", "REQUEST"),
             regex=r"→\s*Coord-a",
             colours=((hhmm(NOW - 60, secs=True), "faint"), ("Orc-Alpha", "coral"), ("Coord-a", "blue"),
                      ("REQUEST", "amber bold"))),
        case("log stranger", LOG, "Stranger", order=("Stranger", "→", "all", "NOTE"),
             colours=(("Stranger", "dim"), ("NOTE", "purple"))),
        case("log top senders", LOG, "from", order=("from", "Orc-Alpha 5", "Coord-a 3")),
        case("log top recipients", LOG, "Coord-a 4", order=("to", "Coord-a 4")),
        case("log follows the cursor", "log · beta", "messages ?", cursor=3, colours=(("messages ?", "amber"),)),
        case("one log", None, None, cursor=3, absent=(LOG,)),
        case("an up team's log beside a v1 team", LOG, tweak=beta_v1, cursor=0),
        case("a v1 team has no log", None, None, tweak=beta_v1, cursor=3, absent=("log · ",)),
    ]


def disk_and_alert_cases():
    return [
        case("disk title", "DISK", 0, order=("DISK", "300G free", "10m ago"), colours=(("DISK", "blue bold"),)),
        case("disk teams largest first", "DISK", order=("gamma", "95.0G", "alpha", "80.0G")),
        case("disk largest team bar", "DISK", "gamma", has=("▕" + "█" * 12 + "▏",)),
        case("disk build output over the line", "DISK", "cargo-target 12.0G", has=("40.0G",),
             colours=(("cargo-target 12.0G", "salmon"),)),
        case("disk build output under the line", "DISK", "target 2.0G", has=("6.0G",),
             uncoloured=(("target 2.0G", "salmon"),)),
        case("disk largest build folders", "DISK", "largest", order=("largest", "12.0G", "cargo-target"),
             colours=(("largest", "dim"),)),
        case("disk free under 50 GB", "DISK", 0, tweak=set_volume(30.0), colours=(("30", "salmon"),)),
        case("alerts title", "ALERTS", 0, has=("newest first",), colours=(("╭", "amber"),)),
        case("alert warning", "ALERTS", "build output",
             order=("▲", hhmm(NOW - 60), "alpha", "/t/alpha/wt build output 12.0 GB"),
             colours=(("▲", "amber"), (hhmm(NOW - 60), "faint"), ("alpha", "dim"), ("/t/alpha", "amber"))),
        case("alert red kind", "ALERTS", "blocked for 3 min", order=("▲", hhmm(NOW - 180), "alpha", "Coord-a blocked"),
             colours=(("▲", "salmon"), ("Coord-a blocked", "salmon"))),
        case("alerts newest first", "ALERTS", order=("build output", "blocked for 3 min")),
    ]


def builds_screen_cases():
    title_rows = [case(f"BUILDS title, {unknown} unreadable, queue {state}", BUILDS, 0, width=80,
                       tweak=set_queue(unknown=unknown, state=state), order=(BUILDS, "6 jobs"),
                       colours=(("╭", "green"),), has=("queue ?",) if state == "?" else (),
                       absent=("unreadable",) if state == "?" else ("unreadable", "queue ?"))
                  for unknown in (1, 0, 7) for state in ("ok", "?")]
    return title_rows + [
        case("queue ? beside a warm", BUILDS, 0, width=80, tweak=set_builds(unknown_empty_queue, [WARM]),
             has=("queue ?",), colours=(("queue ?", "amber"),)),
        case("queue ? alone, no box", None, None, width=80, tweak=set_builds(unknown_empty_queue),
             absent=("BUILDS",)),
        *(case(f"no {word} in BUILDS at {width}", BUILDS, width=width, lower=True, absent=(word,))
          for width in (80, 120) for word in ("load", "broken", "unreadable")),
        case("hold uncut at 120", BUILDS, "#1 alpha · Coord-b", order=("#1 alpha · Coord-b", "held warm", "wait 3m")),
        case("pid gone uncut at 120", BUILDS, "● alpha · Coord-b", has=("pid gone",)),
    ]


def broadcast_cases():
    team = "alpha · 2 sessions"
    return [
        case("fleet mail apart from broadcasts", "FLEET", tweak=broadcasts, regex=r"✉2(?!\d)", has=("◎287",),
             absent=("✉289",)),
        case("team mail apart from broadcasts", team, "lanes", tweak=broadcasts, regex=r"✉ 2(?!\d)",
             order=("lanes", "✉ 2", "◎ 287", "today"), absent=("289",)),
        case("badge mail with its age", team, "Sess-A", tweak=broadcasts, has=("✉2 5m",)),
        case("badge broadcasts only", team, "Sess-B", tweak=broadcasts, has=("◎12",), absent=("✉",)),
        case("focus mail and broadcasts", focus("Sess-B"), tweak=broadcasts, cursor=1,
             has=("✉ 0 waiting", "◎ 12 broadcasts")),
    ]


def fitting_screens():
    """(label, snapshot maker, width, render kwargs, checks) for every screen that must fit its width; checks names
    what else holds: every box whole, FLEET and ALERTS present, the broadcast ring in FLEET."""
    views = ({}, {"cursor": 1, "expanded": {"alpha/a", "alpha/orc"}}, {"cursor": 3, "all_agents": True})
    for label, snap in (("render", render_snapshot), ("tall", tall_snapshot)):
        for width in (30, 80, 120, 180, 240):
            for view in views:
                yield label, snap, width, view, {"boxes", "fleet"}
    for width in (1, 10, 20, 29):
        for height in (None, 8):
            yield "tall", tall_snapshot, width, {"cursor": 5, "height": height}, set()
    sparse = {"teams": [{"name": "t", "sessions": [{"name": "Coord-a", "herdr": {}}]}]}
    for label, snap in (("sparse", sparse), ("no teams", {"teams": []}), ("empty", {})):
        for width in (30, 80, 120, 180):
            for height in (None, 10):
                yield label, lambda snap=snap: copy.deepcopy(snap), width, {"height": height}, set()
    for width in sorted({30, 80, 120, 180, *BUDGET_WIDTHS}):
        for cursor in (0, 1):
            yield "moot", broadcast_snapshot, width, {"cursor": cursor}, {"boxes", "ring"}


class RenderTests(RenderCase):
    """render.py: the screen tables, every screen's width, the golden file, the key line, sparkline."""

    def test_each_screen_row_shows_its_facts_and_colours(self):
        self.check_cases(header_cases() + fleet_cases() + team_cases() + halted_cases() + focus_cases()
                         + log_cases() + disk_and_alert_cases() + builds_screen_cases() + broadcast_cases())

    def test_every_screen_fits_its_width(self):
        for label, snap, width, view, checks in fitting_screens():
            with self.subTest(snap=label, width=width, view=view):
                rows = self.r.render(snap(), width, **view)
                self.assertIsInstance(rows, list)
                texts = [row_text(row) for row in rows]
                self.assertEqual([t for t in texts if len(t) > width], [])
                if "boxes" in checks:
                    self.assertEqual(broken_boxes(texts), [])
                if "fleet" in checks:
                    find_box(texts, "FLEET")
                    find_box(texts, "ALERTS")
                if "ring" in checks:
                    self.assertIn("◎287", "\n".join(box_bodies(texts, "FLEET")))

    def test_a_failed_source_shows_a_question_mark(self):
        healthy = copy.deepcopy(self.snap)
        a_team(healthy, "beta").update({"messages": render_messages(), "free_gb": 300.0, "heartbeat_age_s": 5,
                                        "mail_waiting": 0, "msgs_last_hour": 0, "cap": 2,
                                        "disk": {"size_gb": 1.0, "worktrees": []}})
        a_session(healthy, "Kong")["herdr"]["status"] = "idle"
        self.assertGreater(self.screen().count("?"), self.screen(healthy).count("?"))

    def test_fleet_cells_wrap_onto_more_rows_when_they_do_not_fit(self):
        box = self.box(self.rows(width=30), "FLEET")
        text = "\n".join(entry[1] for entry in box)
        for name in ("alpha", "beta", "gamma"):
            self.assertIn(name, text)
        self.assertGreater(len(box), 5, text)

    def test_sparkline_has_one_character_per_count_and_a_zero_is_a_dot(self):
        for counts in ([], [0] * 24, [1, 5, 9], list(range(24)), ["x", None, 3]):
            with self.subTest(counts=counts):
                line = self.r.sparkline(counts)
                self.assertEqual(len(line), len(counts))
                self.assertTrue(set(line) <= set("·▁▂▃▄▅▆▇█"), line)
        self.assertEqual(self.r.sparkline([0, 0]), "··")
        self.assertEqual(self.r.sparkline(["x", None, 3]), "··█")
        self.assertEqual(self.r.sparkline([1, 5, 9])[-1], "█")

    def test_the_render_at_120_matches_the_golden_file(self):
        self.assertTrue(GOLDEN.exists(), f"{GOLDEN} is missing: the coder writes it from the finished render")
        got = "\n".join(row_text(row) for row in self.r.render(render_snapshot(), 120)) + "\n"
        self.assertEqual(got, GOLDEN.read_text(encoding="utf-8"))

    def test_the_key_line_is_the_last_row_centred(self):
        last = self.texts()[-1]
        self.assertEqual(last.strip(), KEY_LINE)
        self.assertLessEqual(abs(len(last) - len(last.lstrip()) - (120 - len(KEY_LINE)) // 2), 1, last)


class RenderHaltedTests(RenderCase):
    """A halted team with sessions: no box, no visible sessions, never under the cursor."""

    def halted_with_sessions(self):
        """render_snapshot with HALTED gamma holding two sessions, one with a subagent (Q-21)."""
        snap = copy.deepcopy(self.snap)
        a_team(snap, "gamma")["sessions"] = [
            render_session("gamma", "orc", "Orc-Gamma", "orc"),
            render_session("gamma", "g", "Coord-g", "lane", agents=[render_agent("g1", description="gjob")])]
        return snap

    def test_a_halted_team_with_sessions_has_no_box_and_no_visible_sessions(self):
        snap = self.halted_with_sessions()
        ids = [sid for sid, _, _ in self.r.visible(snap)]
        self.assertEqual(ids, ["alpha/orc", "alpha/a", "alpha/b", "beta/kong"])
        screen = self.screen(snap)
        self.assertNotIn("gamma · 2 sessions", screen)
        row, text, x0 = self.line(self.box(self.rows(snap), "halted"), "gamma")
        self.assertInOrder(text, "■ gamma", "halted")

    def test_the_cursor_never_lands_on_a_halted_teams_session(self):
        snap = self.halted_with_sessions()
        last = len(self.r.visible(snap)) - 1
        for cursor in (0, last - 1, last, last + 1, last + 5):
            for all_agents in (False, True):
                with self.subTest(cursor=cursor, all_agents=all_agents):
                    texts = self.texts(snap, cursor=cursor, all_agents=all_agents)
                    screen = "\n".join(texts)
                    for name in ("Orc-Gamma", "Coord-g", "gjob"):
                        self.assertNotIn(name, screen)
                    marked = [t for t in texts if "▸" in t]
                    self.assertEqual(len(marked), 1, marked)
                    self.assertNotIn("Gamma", marked[0])

    def test_all_agents_lists_none_of_a_halted_teams_agents(self):
        screen = self.screen(self.halted_with_sessions(), all_agents=True)
        self.assertRegex(screen, r"(?<![0-9A-Za-z])2 total")      # not "12 total" (D532, #4564)

    def test_a_down_team_with_sessions_keeps_its_box_and_visible_sessions(self):
        snap = self.halted_with_sessions()
        self.assertIn("beta/kong", [sid for sid, _, _ in self.r.visible(snap)])
        row, text, x0 = self.box(self.rows(snap), "beta · 1 session")[0]
        self.assertIn("down", text)
        self.assertIn("Kong", self.box_text(self.rows(snap, cursor=3), "beta · 1 session"))


class RenderFocusTests(RenderCase):
    """The focus box: every flag whole, and the expanded detail in the right column."""

    def test_every_flag_and_held_mail_show_whole_in_the_focus_box(self):
        snap = copy.deepcopy(self.snap)
        s = a_session(snap, "Coord-a")
        s["flags"].update(waiting_on_finished_child=True, typing=True, api_error=True)
        s.update(draft_since=NOW - 20, api_error="overloaded", idle_exit_in_s=18000)
        rows = self.rows(snap, cursor=CURSOR["Coord-a"])
        self.assertEqual(broken_boxes([row_text(r) for r in rows]), [])
        body = [text for _, text, _ in self.box(rows, "Opus 5.5 · Coord-a")[1:-1]]
        for word in ("child done", "blocked 3m", "typing", "api error", "exit 5h", "held 2"):
            with self.subTest(word=word):
                found = [line for line in body if word in line]
                self.assertTrue(found, f"{word!r} not in the focus box: {body}")
                self.assertNotIn("…", found[0], word)

    def test_expanded_adds_the_recent_tools_and_messages(self):
        right = [t[LEFT_120 + 1:] for t in self.texts(cursor=0, expanded={"alpha/orc"})]
        tool = [t for t in right if "tool" in t and "render.py" in t]
        self.assertEqual(len(tool), 1, right)
        self.assertInOrder(tool[0], "tool", "Read", "render.py")
        msg = [t for t in right if "msg" in t and "look again" in t]
        self.assertEqual(len(msg), 1, right)
        self.assertInOrder(msg[0], "msg", "→", hhmm(NOW - 120), "Coord-a", "REQUEST", "look again")


class RenderAgentsTests(RenderCase):
    """The agents lines under the focus box: the cursor session's subagents, or every session's with all_agents."""

    def right(self, **kwargs):
        rows = self.rows(**kwargs)
        return rows, [row_text(r)[LEFT_120 + 1:] for r in rows]

    def one(self, texts, needle):
        found = [n for n, t in enumerate(texts) if needle in t]
        self.assertEqual(len(found), 1, f"{needle!r}: {texts}")
        return found[0]

    def test_the_header_counts_running_and_total(self):
        rows, right = self.right(cursor=1)
        n = self.one(right, "agents · ")
        self.assertInOrder(right[n], "agents · 1 running · 2 total", "⏎ expand")
        self.assertWord(colour_of(rows[n], "⏎ expand", LEFT_120 + 1), "faint", "expand")

    def test_rows_by_start_with_mark_number_description_lane_and_timer(self):
        rows, right = self.right(cursor=1)
        done, running = self.one(right, "1: baseline"), self.one(right, "2: port")
        self.assertLess(done, running)
        self.assertRegex(right[done], r"✓ 1: baseline tests")
        self.assertIn("3:20", right[done])
        self.assertRegex(right[running], r"●   2: port")
        self.assertIn("…", right[running])
        self.assertNotIn("failing tests", right[running])
        self.assertIn("15:00", right[running])
        self.assertWord(colour_of(rows[done], "✓", LEFT_120 + 1), "green", "finished")
        self.assertWord(colour_of(rows[running], "●", LEFT_120 + 1), "blue", "running")
        self.assertWord(colour_of(rows[running], "━", LEFT_120 + 1), "blue", "lane")
        self.assertWord(colour_of(rows[running], "·", LEFT_120 + 1), "faint", "track")

    def test_a_stalled_agent_and_the_other_badges(self):
        cases = (("stalled", "stalled", "salmon"), ("waiting_on_finished_child", "waits on finished child", "salmon"),
                 ("orphan", "orphan", "amber"))
        for flag, badge, colour in cases:
            with self.subTest(flag):
                snap = copy.deepcopy(self.snap)
                a_session(snap, "Coord-a")["agents"][0]["flags"][flag] = True
                rows, right = self.right(snap=snap, cursor=1)
                n = self.one(right, "2: port")
                self.assertIn(badge, right[n])
                self.assertWord(colour_of(rows[n], badge, LEFT_120 + 1 + right[n].index("2: port")), colour, badge)
                if flag == "stalled":
                    self.assertWord(colour_of(rows[n], "■", LEFT_120 + 1), "salmon", "stalled mark")

    def test_expanded_adds_type_tokens_and_last_write(self):
        rows, right = self.right(cursor=1, expanded={"alpha/a"})
        detail = [t for t in right if "coder" in t]
        self.assertEqual(len(detail), 1, right)
        self.assertInOrder(detail[0], "coder", "token", "last write 40s ago")
        self.assertTrue("12345" in detail[0] or "12.3k" in detail[0], detail[0])
        self.assertIn("last write 16m ago", "\n".join(right))
        self.assertNotIn("last write", self.screen(cursor=1))

    def lane_columns(self, right, needle):
        """(first track cell, first ━, last ━) of the one agent row holding needle, in right-column columns."""
        text = right[self.one(right, needle)]
        at = text.index(needle)
        start = min(text.index(c, at) for c in "·━" if c in text[at:])
        return start, text.index("━", at), text.rindex("━")

    def badged(self):
        """Coord-a's agents plus a3: a3 starts and last writes when a1 does and carries two badges."""
        snap = copy.deepcopy(self.snap)
        a_session(snap, "Coord-a")["agents"].append(render_agent(
            "a3", description="badged twin", depth=1,
            flags={"stalled": False, "waiting_on_finished_child": True, "orphan": True}))
        return snap

    def test_every_lane_starts_at_one_column_with_or_without_badges(self):
        rows, right = self.right(snap=self.badged(), cursor=1)
        starts = {needle: self.lane_columns(right, needle)[0] for needle in ("1: basel", "2: port", "3: badge")}
        self.assertIn("waits on finished child", right[self.one(right, "3: badge")])
        self.assertEqual(len(set(starts.values())), 1, f"{starts}\n" + "\n".join(right))

    def test_equal_times_map_to_the_same_lane_columns(self):
        rows, right = self.right(snap=self.badged(), cursor=1)
        plain, badged = self.lane_columns(right, "2: port"), self.lane_columns(right, "3: badge")
        self.assertEqual(plain, badged, "\n".join(right))

    def test_with_all_agents_every_lane_starts_at_one_column(self):
        snap = copy.deepcopy(self.snap)
        a_session(snap, "Orc-Alpha")["agents"] = [render_agent("o1", description="read the spec", depth=1,
                                                               started=NOW - 500)]
        a_session(snap, "Coord-a")["agents"][0]["flags"]["stalled"] = True
        rows, right = self.right(snap=snap, cursor=0, all_agents=True)
        starts = {needle: self.lane_columns(right, needle)[0]
                  for needle in (": basel", ": port", ": read")}
        self.assertEqual(len(set(starts.values())), 1, f"{starts}\n" + "\n".join(right))

    def test_all_agents_lists_every_sessions_agents_with_the_session_name(self):
        rows, right = self.right(cursor=0, all_agents=True)
        self.assertIn("all sessions", right[self.one(right, "agents · ")])
        n = self.one(right, "2: port")
        self.assertWord(colour_of(rows[n], "Coord-a", LEFT_120 + 1 + right[n].index("2: port")), "dim", "session")
        self.assertNotIn("agents · ", self.screen(cursor=0))


_AGENT_ROW = re.compile(r"^[✓■●] (\d+): (task-\d+)")
_MORE_ROW = re.compile(r"^\s*\+(\d+) more\s*$")


def many_agents(sessions, total):
    """tall_snapshot with `total` running depth-1 agents dealt round the named alpha sessions; agent g (0-based)
    starts g * 10 s after the first and is described `task-<g+1>`, so start order is task order."""
    snap = tall_snapshot()
    for name in sessions:
        a_session(snap, name)["agents"] = []
    for g in range(total):
        a_session(snap, sessions[g % len(sessions)])["agents"].append(render_agent(
            f"g{g}", description=f"task-{g + 1:02d}", depth=1, started=NOW - 3000 + 10 * g))
    return snap


class RenderAgentsCutTests(RenderCase):
    """Rework 3, T2: an unboxed agents list taller than the room shows its header, its first rows in order and a
    last `+n more` row counting the rest; it is dropped only when not even those two rows fit. Boxes stay whole."""

    ALL = ("Orc-Alpha", "Coord-a", "Coord-b")

    def column(self, rows, width):
        """The middle region's rows of the column the dock is in: the right column at 120, the one column below."""
        texts = middle_rows([row_text(row) for row in rows])
        return [t[LEFT_120 + 1:] for t in texts] if width >= 120 else texts

    def cut_faults(self, rows, width, height, total):
        """What breaks T2 on one screen whose agents list cannot fit: the header, the first rows 1..k in order, a
        last `+n more` with n = total - k, rows <= height, the `▸` row on screen, no box cut open."""
        texts, column = [row_text(row) for row in rows], self.column(rows, width)
        heads = [y for y, t in enumerate(column) if "agents · " in t]
        if len(heads) != 1:
            return [f"{len(heads)} agents headers"]
        listed = column[heads[0] + 1:]
        shown = [m.groups() for m in map(_AGENT_ROW.match, (t.strip() for t in listed)) if m]
        faults = [] if len(texts) <= height else [f"{len(texts)} rows"]
        if [n for n, _ in shown] != [str(i) for i in range(1, len(shown) + 1)] or \
                [d for _, d in shown] != [f"task-{i:02d}" for i in range(1, len(shown) + 1)]:
            faults.append(f"not the first rows in order: {shown}")
        more = _MORE_ROW.match(listed[len(shown)]) if len(listed) > len(shown) else None
        if more is None or int(more[1]) != total - len(shown):
            faults.append(f"after {len(shown)} rows, not `+{total - len(shown)} more`: {listed[len(shown):][:1]}")
        if len([t for t in texts if "▸" in t]) != 1:
            faults.append("no `▸` row")
        focus = coral_box(rows)
        if focus is not None and not focus[1]:
            faults.append("the focus box is cut open")
        boxed = column if width >= 120 else texts[texts.index(next(t for t in texts if "agents · " in t)):]
        return faults + broken_boxes(boxed)

    def test_one_sessions_long_list_at_120_shows_its_first_rows_and_counts_the_rest(self):
        self.check_120(many_agents(("Coord-a",), 40), cursor=1, total=40)

    def test_all_agents_long_list_at_120_shows_its_first_rows_and_counts_the_rest(self):
        self.check_120(many_agents(self.ALL, 42), cursor=0, total=42, all_agents=True)

    def check_120(self, snap, cursor, total, **kwargs):
        """Every height 20..50 at 120: where the room under the focus box (and its gap) holds at least 2 rows the
        list is cut as T2 says and fills that room; where it holds fewer the list is absent."""
        bad = {}
        for height in range(20, 51):
            rows = self.rows(snap, 120, cursor=cursor, height=height, **kwargs)
            column, focus = self.column(rows, 120), coral_box(rows)
            room = len(column) - (len(focus[0]) + 1 if focus else 0)
            if room < 2:
                faults = [t for t in column if "agents · " in t]
            else:
                faults = self.cut_faults(rows, 120, height, total)
                if not faults and not _MORE_ROW.match(column[-1]):
                    faults = [f"the list does not fill the {room} rows under the focus box"]
            if faults:
                bad[height] = faults
        self.assertEqual(bad, {})

    def test_long_lists_under_120_with_a_height_show_their_first_rows_and_count_the_rest(self):
        cases = ((many_agents(("Coord-a",), 40), 1, 40, {}), (many_agents(self.ALL, 42), 0, 42, {"all_agents": True}))
        for snap, cursor, total, kwargs in cases:
            for height in (30, 40, 50):
                rows = self.rows(snap, 80, cursor=cursor, height=height, **kwargs)
                with self.subTest(total=total, height=height):
                    self.assertEqual(self.cut_faults(rows, 80, height, total), [])

    def test_a_list_with_room_shows_whole_without_more(self):
        for width in (120, 80):
            for kwargs in ({"cursor": 1}, {"cursor": 0, "all_agents": True}):
                snap = many_agents(("Coord-a",) if "all_agents" not in kwargs else self.ALL, 5)
                column = self.column(self.rows(snap, width, height=60, **kwargs), width)
                shown = [m[2] for m in map(_AGENT_ROW.match, (t.strip() for t in column)) if m]
                with self.subTest(width=width, **kwargs):
                    self.assertEqual(shown, [f"task-{i:02d}" for i in range(1, 6)], column)
                    self.assertEqual([t for t in column if _MORE_ROW.match(t)], [])



class RenderDiskTests(RenderCase):
    """The DISK box's build parts: whole, largest first, wrapped onto their worktree's rows."""

    def test_every_build_part_shows_whole_largest_first_on_its_worktrees_rows_at_every_width(self):
        # Rework 3, T1: together the six parts are far wider than any body, so they wrap onto continuation rows.
        snap = copy.deepcopy(self.snap)
        a_team(snap, "alpha")["disk"]["worktrees"] = [
            {"path": "/t/alpha/wt-all-parts", "size_gb": 4000.0, "parts": dict(WRAP_PARTS)},
            {"path": "/t/alpha/wt-other", "size_gb": 6.0, "parts": {"target": 2.0}}]
        expected = [f"{p} {WRAP_PARTS[p]:.1f}G" for p in sorted(WRAP_PARTS, key=lambda p: -WRAP_PARTS[p])]
        for width in (120, 80, 30):
            body = (53 if width >= 120 else width) - 4
            bodies = box_bodies(self.texts(snap, width), "DISK")
            blocks = disk_blocks(bodies)
            with self.subTest(width=width):
                self.assertEqual([b for b in bodies if re.search(r"\+\d", b)], [], "no +n on the DISK rows")
                self.assertIn("wt-all-parts", blocks, bodies)
                head, shown = blocks["wt-all-parts"]
                self.assertEqual(head, "4000.0G", bodies)
                self.assertEqual(shown, [item for item in expected if len(item) <= body - 2], bodies)
                self.assertEqual(blocks.get("wt-other"), ("6.0G", ["target 2.0G"]), bodies)


class RenderAlertsTests(RenderCase):
    """The ALERTS box: newest first, red kinds salmon, at most ALERT_ROWS with a height."""

    def log(self, n):
        return [{"key": f"over_cap:t{i}:cap", "kind": "over_cap", "team": f"t{i}", "session": None,
                 "text": f"alert number {i}", "since": NOW - i} for i in range(n)]

    def test_with_a_height_at_most_alert_rows_and_the_rest_counted(self):
        box = self.box(self.rows(alert_log=self.log(9), height=40), "ALERTS")
        self.assertEqual(sum("▲" in t for _, t, _ in box), self.r.ALERT_ROWS)
        self.assertIn("+3 more", box[0][1])
        whole = self.box(self.rows(alert_log=self.log(9)), "ALERTS")
        self.assertEqual(sum("▲" in t for _, t, _ in whole), 9)


class RenderLayoutTests(RenderCase):
    """Columns by width, the cursor's team first, and pinning with a height."""

    def test_two_columns_at_120(self):
        texts = self.texts()
        self.assertTrue([t for t in texts if "alpha · 3 sessions" in t and "Opus 5.5 · Orc-Alpha" in t], texts)
        self.assertEqual(find_box(texts, "alpha · 3 sessions")[1:], (0, LEFT_120 - 1))
        self.assertEqual(find_box(texts, "Opus 5.5 · Orc-Alpha")[1:], (LEFT_120 + 1, 119))

    def test_team_boxes_go_two_across_at_180(self):
        texts = self.texts(width=180)
        left = 180 - 54
        self.assertTrue([t for t in texts if "alpha · 3 sessions" in t and "beta · 1 session" in t], texts)
        _, x0, x1 = find_box(texts, "alpha · 3 sessions")
        self.assertEqual(x1 - x0 + 1, (left - 1) // 2)
        _, x0, x1 = find_box(texts, "halted")
        self.assertEqual((x0, x1), (0, left - 1))
        _, x0, x1 = find_box(texts, "Opus 5.5 · Orc-Alpha")
        self.assertEqual((x0, x1), (left + 1, 179))

    def test_one_column_under_120(self):
        texts = self.texts(width=80)
        self.assertFalse([t for t in texts if "alpha · 3 sessions" in t and "Opus 5.5" in t])
        focus = find_box(texts, "Opus 5.5 · Orc-Alpha")
        self.assertEqual(focus[1:], (0, 79))
        for title in ("alpha · 3 sessions", "beta · 1 session", "halted"):
            y, x0, x1 = find_box(texts, title)
            self.assertLess(y, focus[0], title)
            self.assertEqual((x0, x1), (0, 79), title)

    def test_the_cursors_team_box_comes_first_with_a_blue_border(self):
        for cursor, first, second in ((0, "alpha · 3 sessions", "beta · 1 session"),
                                      (3, "beta · 1 session", "alpha · 3 sessions")):
            with self.subTest(cursor=cursor):
                rows = self.rows(cursor=cursor)
                texts = [row_text(r) for r in rows]
                y1, x1, _ = find_box(texts, first)
                y2, x2, _ = find_box(texts, second)
                self.assertLess(y1, y2)
                self.assertWord(colour_at(rows[y1], x1), "blue", "cursor's team")
                self.assertWord(colour_at(rows[y2], x2), "edge", "other team")

    def pinned(self, width, height):
        snap = tall_snapshot()
        cursor = len(self.r.visible(snap)) - 1
        return self.texts(snap, width, cursor=cursor, height=height)

    def test_pinning_at_height_40_keeps_the_top_the_alerts_the_keys_and_the_cursor_row(self):
        for width in (120, 80):
            with self.subTest(width=width):
                texts = self.pinned(width, 40)
                self.assertLessEqual(len(texts), 40)
                self.assertIn("CODETEAM DECK", texts[0])
                self.assertEqual(texts[-1].strip(), KEY_LINE)
                fleet = "\n".join(texts[:12])
                for name in ("alpha", "beta", "gamma", "delta"):
                    self.assertIn(name, fleet)
                find_box(texts, "ALERTS")
                marked = [t for t in texts if "▸" in t]
                self.assertEqual(len(marked), 1, texts)
                self.assertIn("Coord-d29", marked[0])
        find_box(self.pinned(120, 40), "Opus 5.5 · Coord-d29")

    def deep(self, width, name, height=None):
        """tall_snapshot with the cursor on session `name` of delta (30 sessions)."""
        snap = tall_snapshot()
        cursor = [s["name"] for _, _, s in self.r.visible(snap)].index(name)
        return self.rows(snap, width, cursor=cursor, height=height)

    def assertFocusWhole(self, rows, name):
        """The focus box of `name` is on screen from its title to its bottom border, every field line in it."""
        box = self.box(rows, f"Opus 5.5 · {name}")
        texts = [text for _, text, _ in box]
        self.assertTrue(len(texts) > 1 and texts[-1].startswith("╰"), f"the focus box is cut: {texts}")
        for field in ("effort", "ctx", "session", "cache", "mail", "flags"):
            self.assertTrue([t for t in texts[1:-1] if field in t], f"{field!r} not in the focus box: {texts}")

    def test_under_120_with_a_height_the_focus_box_shows_with_the_cursor_row(self):
        for height in (30, 40):
            for name in ("Coord-d15", "Coord-d29"):
                with self.subTest(height=height, name=name):
                    rows = self.deep(80, name, height)
                    texts = [row_text(r) for r in rows]
                    self.assertLessEqual(len(texts), height)
                    marked = [t for t in texts if "▸" in t]
                    self.assertEqual(len(marked), 1, "\n".join(texts))
                    self.assertIn(name, marked[0])
                    self.assertFocusWhole(rows, name)

    def test_at_120_with_a_height_the_focus_box_shows_with_the_cursor_row(self):
        for name in ("Coord-d15", "Coord-d29"):
            with self.subTest(name=name):
                rows = self.deep(120, name, 40)
                self.assertLessEqual(len(rows), 40)
                self.assertIn(name, "".join(row_text(r) for r in rows if "▸" in row_text(r)))
                self.assertFocusWhole(rows, name)

    def test_without_a_height_one_column_keeps_the_focus_box_below_the_left_stack(self):
        texts = [row_text(r) for r in self.deep(80, "Coord-d15")]
        focus = find_box(texts, "Opus 5.5 · Coord-d15")[0]
        for title in ("delta · 30 sessions", "alpha · 3 sessions", "beta · 1 session", "halted"):
            self.assertLess(find_box(texts, title)[0], focus, title)

    def test_short_heights_never_give_more_rows_and_keep_the_header_and_key_line(self):
        for width in (120, 80):
            for height in (10, 5, 2):
                with self.subTest(width=width, height=height):
                    texts = self.pinned(width, height)
                    self.assertLessEqual(len(texts), height)
                    self.assertIn("CODETEAM DECK", texts[0])
                    self.assertEqual(texts[-1].strip(), KEY_LINE)
            for height in (1, 0):
                self.assertLessEqual(len(self.pinned(width, height)), height)


BUDGET_WIDTHS = (80, 120, 150, 180, 186, 240)


def box_bodies(texts, title):
    """The body text of each row of the box titled `title`, between `│ ` and ` │`, right spaces stripped."""
    y, x0, x1 = find_box(texts, title)
    out = []
    for text in texts[y + 1:]:
        if text[x0:x0 + 1] != "│":
            break
        out.append(text[x0 + 2:x1 - 1].rstrip())
    return out


def coral_box(rows):
    """The focus box (the one coral border) as (texts cut to the box, closed): its rows from the title down, and
    whether its bottom border is on screen. None when no coral top corner shows."""
    texts = [row_text(row) for row in rows]
    for y, (row, text) in enumerate(zip(rows, texts)):
        x0 = text.find("╭")
        while x0 >= 0 and not has(colour_at(row, x0), "coral"):
            x0 = text.find("╭", x0 + 1)
        if x0 < 0:
            continue
        x1 = text.index("╮", x0)
        box = [text[x0:x1 + 1]]
        for below in texts[y + 1:]:
            below = below.ljust(x1 + 1)
            box.append(below[x0:x1 + 1])
            if below[x0] == "╰" and below[x1] == "╯":
                return box, True
            if below[x0] != "│" or below[x1] != "│":
                break
        return box, False
    return None


class RenderBudgetTests(RenderCase):
    """The space budget (plan, Rework 2, S1-S2) on the worst case at every width: required fields whole, optional
    fields whole or absent, never cut mid-field. Each width's faults are listed in one assertion."""

    def setUp(self):
        super().setUp()
        self.stress = stress_snapshot()

    def stress_texts(self, width, cursor=0, **kwargs):
        return self.texts(self.stress, width, cursor=cursor, expanded={f"{STRESS_TEAM}/s1"}, **kwargs)

    def test_every_session_row_keeps_its_badge_age_context_and_cost_whole(self):
        for width in BUDGET_WIDTHS:
            texts, faults = self.stress_texts(width), []
            for n, badge in STRESS_BADGES.items():
                prefix = stress_name(n)[:11]
                found = [m.group() for m in (re.search(rf"│ [▸ ][●◐○✓·■?] {re.escape(prefix)}[^│]*", t) for t in texts)
                         if m]
                if len(found) != 1:
                    faults.append(f"{len(found)} team box rows for {prefix!r}")
                    continue
                faults += [f"{fact!r} cut in {found[0]!r}" for fact in (DAY, "100%", "$123.45", badge)
                           if fact not in found[0]]
            with self.subTest(width=width):
                self.assertEqual(faults, [])

    def test_a_running_job_keeps_pid_gone_and_its_timer_and_its_optional_fields_whole_or_absent(self):
        for width in BUDGET_WIDTHS:
            running = [b for b in box_bodies(self.stress_texts(width), "BUILDS") if b.startswith("● ")]
            gone = [b for b in running if "pid gone" in b]
            faults = [] if len(gone) == 1 and "23h59" in gone[0] else [f"pid gone and the timer, whole: {running}"]
            faults += [f"cut: {b!r}" for b in running if b.endswith("…")]
            faults += [f"cost cut: {b!r}" for b in running if "cost" in b and not re.search(r"cost \d+\.\d(\s|$)", b)]
            with self.subTest(width=width):
                self.assertEqual(len(running), 2, running)
                self.assertEqual(faults, [])

    def test_a_queued_job_keeps_its_position_hold_and_wait_and_its_optional_fields_whole_or_absent(self):
        start = rf"start ({re.escape(hhmm(NOW + 1800))}|\?)(\s|$)"
        for width in BUDGET_WIDTHS:
            bodies, faults = [b for b in box_bodies(self.stress_texts(width), "BUILDS") if b.startswith("#")], []
            for n in range(10, 22):
                found = [b for b in bodies if b.startswith(f"#{n} ")]
                if len(found) != 1:
                    faults.append(f"{len(found)} rows for #{n}")
                    continue
                body, hold = found[0], STRESS_HOLDS[n % 4]
                faults += [f"{fact!r} cut in {body!r}" for fact in ([f"held {hold}"] if hold else []) + [f"wait {DAY}"]
                           if fact not in body]
                if body.endswith("…") or ("start" in body and not re.search(start, body)):
                    faults.append(f"an optional field cut: {body!r}")
            with self.subTest(width=width):
                self.assertEqual(faults, [])

    def test_the_waits_row_keeps_med_and_max_whole(self):
        for width in BUDGET_WIDTHS:
            with self.subTest(width=width):
                waits = [b for b in box_bodies(self.stress_texts(width), "BUILDS") if b.startswith("waits")]
                self.assertEqual(waits, [f"waits 24h · full · 123 · med {DAY} · max {DAY}"])

    def test_the_focus_caption_keeps_the_state_word_and_age_for_every_cursor(self):
        for width in BUDGET_WIDTHS:
            faults = []
            for n, state in STRESS_STATE.items():
                found = coral_box(self.rows(self.stress, width, cursor=n - 1))
                if found is None or f"{state} {DAY}" not in found[0][0]:
                    faults.append(f"{state} {DAY} not whole in {found and found[0][0]!r}")
            with self.subTest(width=width):
                self.assertEqual(faults, [])

    def test_the_focus_first_line_keeps_effort_and_role_and_its_team_whole_or_absent(self):
        for width in BUDGET_WIDTHS:
            with self.subTest(width=width):
                box, _ = coral_box(self.rows(self.stress, width, cursor=0))
                lines = [line for line in box if "effort" in line]
                self.assertEqual(len(lines), 1, box)
                self.assertIn("effort ▮▮▮▮▯ xhigh", lines[0])
                self.assertIn("role designer", lines[0])
                self.assertNotIn("…", lines[0], "the team is optional: whole or absent")

    def test_the_team_box_caption_keeps_the_loop_age(self):
        for width in BUDGET_WIDTHS:
            texts = self.stress_texts(width)
            with self.subTest(width=width):
                self.assertEqual([age for age in (DAY, "5s") if not [t for t in texts if f"● up · loop {age}" in t]], [])

    def test_the_log_caption_keeps_held(self):
        caption = "↓123 held 123 queued 123 bcast 123"
        for width in BUDGET_WIDTHS:
            with self.subTest(width=width):
                self.assertTrue([t for t in self.stress_texts(width) if caption in t], f"{caption!r} cut")

    def test_a_halted_row_keeps_its_state_loop_and_mail_whole(self):
        for width in BUDGET_WIDTHS:
            bodies = box_bodies(self.stress_texts(width), "halted")
            for parts in (("halted", f"loop off {DAY}", "✉ 123 waiting"),
                          ("down", "loop off never started", "✉ 456 waiting")):
                with self.subTest(width=width, parts=parts):
                    found = [b for b in bodies if all(p in b for p in parts)]
                    self.assertEqual(len(found), 1, bodies)
                    self.assertInOrder(found[0], *parts)

    def test_every_disk_worktree_keeps_its_size_and_shows_every_build_part_whole_largest_first_on_its_rows(self):
        expected = {"234.5G": STRESS_PARTS, "6.0G": {"target": 2.0}}
        for width in BUDGET_WIDTHS:
            bodies = box_bodies(self.stress_texts(width), "DISK")
            text = "\n".join(bodies)
            faults = [f"{size!r} cut" for size in ("456.7G", "789.0G", "234.5G", "6.0G", "largest 111.1G")
                      if size not in text]
            faults += [f"+n on a DISK row: {b!r}" for b in bodies if re.search(r"\+\d", b)]
            blocks = disk_blocks(bodies)
            sizes = sorted(size for size, _ in blocks.values())
            if sizes != sorted(expected):
                faults.append(f"worktree rows {sizes}, not {sorted(expected)}")
            for size, shown in blocks.values():
                parts = expected.get(size, {})
                whole = [f"{p} {parts[p]:.1f}G" for p in sorted(parts, key=lambda p: -parts[p])]
                if shown != whole:
                    faults.append(f"the {size} worktree's parts, whole and largest first: {shown} not {whole}")
            with self.subTest(width=width):
                self.assertEqual(faults, [], "\n".join(bodies))

    def test_the_header_keeps_its_counts_whole_and_drops_the_clock_and_lanes_whole(self):
        # With a team filter the required fields alone take 90 cells, so that case starts at 120.
        cases = [(width, None) for width in BUDGET_WIDTHS] + [(width, STRESS_TEAM) for width in BUDGET_WIDTHS[1:]]
        for width, team_filter in cases:
            header = self.texts(self.stress, width, team_filter=team_filter)[0]
            required = ["CODETEAM DECK", "1 UP", "0 HALTED", "▲ 123 ALERTS", "123 source errors",
                        f"team {team_filter}"] if team_filter else [
                        "CODETEAM DECK", "2 UP", "2 HALTED", "▲ 123 ALERTS", "123 source errors"]
            with self.subTest(width=width, team_filter=team_filter):
                self.assertEqual([fact for fact in required if fact not in header], [], header)
                self.assertNotIn("…", header, "the clock and LANES WORKING are whole or absent")


S3_HEIGHTS = range(6, 61)
S3_WIDTHS = (80, 120)
_S3_SCREENS = {}


def s3_screens(render):
    """{(width, cursor, expanded): (the cursor's name, {height: rows})} for every sample the middle-region tests
    take, rendered once per run (660 screens) from stress_snapshot: the cursor on the first, a middle and the last
    visible session, detail off and on."""
    if not _S3_SCREENS:
        snap = stress_snapshot()
        vis = render.visible(snap)
        for cursor in (0, len(vis) // 2, len(vis) - 1):
            sid, _, session = vis[cursor]
            for expanded in (None, {sid}):
                for width in S3_WIDTHS:
                    _S3_SCREENS[width, cursor, bool(expanded)] = (session["name"], {
                        height: render.render(snap, width, cursor=cursor, expanded=expanded, height=height)
                        for height in S3_HEIGHTS})
    return _S3_SCREENS


def middle_rows(texts):
    """The screen rows between the pinned top (header, legend, blank, FLEET box) and the pinned bottom (ALERTS box
    and the key line)."""
    fleet = next((y for y, t in enumerate(texts) if t.startswith("╭─ FLEET")), None)
    if fleet is not None:
        start = next((y for y in range(fleet + 1, len(texts)) if texts[y].startswith("╰")), len(texts) - 1) + 1
    else:
        start = 0
        while start < len(texts) and ("CODETEAM DECK" in texts[start] or "■ orc" in texts[start]
                                      or not texts[start].strip()):
            start += 1
    end = len(texts) - (1 if texts and texts[-1].strip() == KEY_LINE else 0)
    end = next((y for y in range(start, end) if texts[y].startswith("╭─ ALERTS")), end)
    return texts[start:end]


# slow: the first of these tests to run renders the 660 S3 samples (~7 ms each, about 4.6 s); the rest reuse them.
class RenderMiddleTests(RenderCase):
    """The middle region with a height (plan, Rework 2, S3): every height 6..60 at 80 and 120, the cursor first, in
    the middle and last, detail off and on. Each sample lists the heights that break the rule."""

    def screens(self):
        return s3_screens(self.r).items()

    def test_never_more_rows_than_the_height(self):
        for (width, cursor, expanded), (_, screens) in self.screens():
            with self.subTest(width=width, cursor=cursor, expanded=expanded):
                self.assertEqual([h for h, rows in screens.items() if len(rows) > h], [])

    def test_the_cursor_row_shows_once_whenever_the_middle_has_a_row(self):
        for (width, cursor, expanded), (name, screens) in self.screens():
            bad = []
            for height, rows in screens.items():
                texts = [row_text(row) for row in rows]
                marked = [t for t in texts if "▸" in t]
                if middle_rows(texts) and not (len(marked) == 1 and name[:11] in marked[0]):
                    bad.append(height)
            with self.subTest(width=width, cursor=cursor, expanded=expanded):
                self.assertEqual(bad, [], f"heights without the one `▸` row of {name}")

    def test_the_focus_box_is_whole_or_absent(self):
        for (width, cursor, expanded), (_, screens) in self.screens():
            with self.subTest(width=width, cursor=cursor, expanded=expanded):
                self.assertEqual([h for h, rows in screens.items() if (coral_box(rows) or (0, True))[1] is False], [],
                                 "heights where the focus box is cut open")


class RenderDrawTests(RenderCase):
    """palette() and _placements(): what draw puts on the screen, without curses."""

    def test_palette_256_gives_the_xterm_numbers(self):
        words = {"coral": 173, "purple": 183, "teal": 80, "blue": 111, "green": 114, "sky": 117, "amber": 221,
                 "salmon": 210, "dim": 243, "edge": 241, "faint": 238, "orange": 215, "pulse2": 72, "pulse3": 65}
        got = self.r.palette(256)
        self.assertEqual({word: got.get(word) for word in words}, words)

    def test_palette_under_256_gives_the_16_colour_fallback(self):
        import curses
        fallback = {"coral": curses.COLOR_RED, "purple": curses.COLOR_MAGENTA, "teal": curses.COLOR_CYAN,
                    "blue": curses.COLOR_BLUE, "green": curses.COLOR_GREEN, "sky": curses.COLOR_CYAN,
                    "amber": curses.COLOR_YELLOW, "salmon": curses.COLOR_RED}
        for colours, extra in ((8, {}), (16, {"orange": curses.COLOR_YELLOW, "pulse2": curses.COLOR_GREEN})):
            with self.subTest(colours=colours):
                want = fallback | extra
                got = self.r.palette(colours)
                self.assertEqual({word: got.get(word) for word in want}, want)
                for grey in ("dim", "edge", "faint"):
                    self.assertNotIn(got.get(grey), (243, 241, 238), grey)
                if colours == 16:
                    self.assertEqual(got["pulse3"], got["dim"])

    def covered(self, placements, y):
        return {x + n for py, x, text, _ in placements if py == y for n in range(len(text))}

    def test_placements_keep_the_last_column_on_every_row_but_the_last_screen_row(self):
        rows = [[("a" * 6, "green"), ("b" * 4, None)] for _ in range(5)]
        got = self.r._placements(rows, 3, 10)
        self.assertEqual({y for y, _, _, _ in got}, {0, 1, 2})
        self.assertEqual(self.covered(got, 0), set(range(10)))
        self.assertEqual(self.covered(got, 1), set(range(10)))
        self.assertEqual(self.covered(got, 2), set(range(9)))
        self.assertIn((0, 0, "a" * 6, "green"), got)

    def test_placements_clip_text_to_the_width(self):
        got = self.r._placements([[("x" * 15, None)], [("y", None)]], 2, 10)
        self.assertEqual(self.covered(got, 0), set(range(10)))
        self.assertFalse([p for p in got if p[1] + len(p[2]) > 10], got)

    def test_placements_never_place_more_rows_than_the_height(self):
        rows = self.rows(tall_snapshot())
        got = self.r._placements(rows, 40, 120)
        self.assertEqual(max(y for y, _, _, _ in got), 39)


class NoLoadRunner(dict):
    """A runner whose load fields must never be read (R-16)."""

    def __getitem__(self, key):
        if key in ("load", "load_max", "load_hold"):
            raise AssertionError(f"read {key}")
        return super().__getitem__(key)

    def get(self, key, default=None):
        if key in ("load", "load_max", "load_hold"):
            raise AssertionError(f"read {key}")
        return super().get(key, default)


F_RUN, D_RUN2, D_RUN = (re.compile(rf"{ticket}\s*$") for ticket in ("f-run", "d-run2", "d-run"))
D_Q1, D_Q2, D_Q3 = (re.compile(rf"d-q{n}\s*$") for n in (1, 2, 3))


def panel(queue, warms=(), largest=()):
    return {"queue": queue, "warms": list(warms), "largest": list(largest), "procs": {}}


def live(**fields):
    """The empty queue with a live runner: the box shows, with no job, wait or warm under it."""
    return {**render_empty_queue(), "runner": render_runner(**fields)}


def changed(queue, name, change):
    """queue with change applied to its class `name`."""
    change(queue_class(queue, name))
    return queue


def one_running(**fields):
    running = render_job("f-run", "full", "running", session="Coord-a", **fields)
    return {**render_empty_queue(), "classes": [render_class("full", 1, [running])]}


def junk_jobs():
    queue = render_queue()
    queue_class(queue, "full")["running"].insert(0, "junk")
    queue_class(queue, "dev")["queued"].insert(0, 7)
    return queue


def builds_runner_cases():
    stale = {**render_empty_queue(), "runner": render_runner(state="stale", beat_age_s=125)}
    unknown = ((dict(used=None), "?/6"), (dict(budget=None), "3/?"), (dict(swap=None), "swap ?"))
    return [
        case("live runner budget and swap", line="budget", builds=panel(render_queue()),
             has=("budget ▕███   ▏ 3/6", "swap ▕██▌  ▏ 50%")),
        case("live runner, no load reading", builds=panel(render_queue()), lower=True, absent=("load",)),
        *(case(f"unknown {changes}", line="budget", builds=panel(live(**changes)), has=(shown,), absent=("nan",))
          for changes, shown in unknown),
        case("every runner number unknown", line="budget",
             builds=panel(live(used=None, budget=None, swap=None, swap_max=None)), has=("?/?", "swap ?"),
             absent=("nan",)),
        case("stale runner", line="no live runner", builds=panel(stale, [WARM]),
             has=("no live runner (last beat 2m ago)",), colours=(("no live runner", "amber"),)),
        case("stale runner, no numbers", builds=panel(stale, [WARM]), absent=("budget",)),
        *(case(f"{state} runner", line="no live runner", absent=("last beat",), colours=(("no live runner", "amber"),),
               builds=panel({**render_empty_queue(), "runner": render_runner(state=state)}, [WARM]))
          for state in ("none", "?")),
        *(case(f"no teams row for a {state} runner", has=("no live runner",), absent=("teams", "moot"),
               builds=panel(live(state=state, teams={"moot": {"running": 8, "waiting": 3}}), [WARM]))
          for state in ("stale", "none", "?")),
        *(row for runner in ("junk", None, [1, 2], 7) for row in (
            case(f"runner {runner!r}, queued rows still render", line=D_Q1,
                 builds=panel({**render_queue(), "runner": runner}), has=("#1 alpha · Coord-b",)),
            case(f"runner {runner!r} is no live runner", builds=panel({**render_queue(), "runner": runner}),
                 has=("no live runner",)))),
    ]


def builds_job_cases():
    six_hours = {**render_empty_queue(), "classes": [render_class("full", 1, n=3, median_s=120.0, max_s=600.0,
                                                                  window_h=6),
                                                     render_class("pre", 2, broken=1, window_h=6)]}
    return [
        *(case(f"counts without broken {broken}", line="running", exact="■ 3 running   ■ 3 queued",
               builds=panel(changed(render_queue(), "pre", lambda c, n=broken: c.update(broken=n))))
          for broken in (1, 0, 7)),
        case("running longest first", builds=panel(render_queue()), before=(F_RUN, D_RUN2, D_RUN)),
        case("running row", line=F_RUN, builds=panel(render_queue()),
             order=("●", "alpha · Coord-a", "10:00", "run", "cost 4.0", "f-run"), colours=(("cost 4.0", "dim"),)),
        case("running slot whose pid is gone", line=D_RUN, builds=panel(render_queue()),
             order=("●", "alpha · Coord-b", "pid gone", "1:00", "slot", "cost 1.0", "d-run"),
             colours=(("pid gone", "salmon"),)),
        case("live pid", line=F_RUN, builds=panel(render_queue()), absent=("pid gone",)),
        case("pid alive unknown", line=D_RUN, absent=("pid gone",), builds=panel(changed(
            render_queue(), "dev", lambda c: c["running"][0].update(pid_alive=None)))),
        *(case(f"cost {cost}", line=F_RUN, has=(shown,), builds=panel(one_running(
            started=NOW - 600, pid=4242, cost=cost, running_s=600, pid_alive=True)))
          for cost, shown in ((0.0, "cost 0.0"), (None, "cost ?"))),
        case("no kind", line=F_RUN, builds=panel(one_running(kind=None, running_s=60)),
             order=("alpha · Coord-a", "1:00", "?")),
        case("queued in the order given", builds=panel(render_queue()), before=(D_Q1, D_Q2, D_Q3)),
        case("queued with a hold", line=D_Q1, builds=panel(render_queue()),
             order=("#1 alpha · Coord-b", "held warm", "wait 3m", f"start {hhmm(NOW + 1800)}", "d-q1"),
             colours=(("held warm", "amber"),)),
        case("queued without a start", line=D_Q2, builds=panel(render_queue()),
             order=("#2 alpha · Orc-Alpha", "wait 1m", "start ?", "d-q2"), colours=(("wait ", "dim"),),
             absent=("held",)),
        case("queued without a position", line=D_Q3, builds=panel(render_queue()),
             order=("#? alpha · Coord-c", "wait 50s", "start ?", "d-q3")),
        case("waits per class", line=re.compile(r"waits \d+h ·"), builds=panel(render_queue()),
             has=("waits 24h · full · 3 · med 2m · max 10m",), colours=(("waits", "dim"),)),
        case("waits over a shorter window", builds=panel(six_hours),
             has=("waits 6h · full · 3 · med 2m · max 10m",), absent=("· pre ·",)),
        case("no broken row", builds=panel(render_queue()), absent=("× pre broken 1",)),
        case("warm row", line="warm held", builds=panel({}, [WARM]), order=("warm", "held", "1m", "wt2"),
             colours=(("warm", "dim"),)),
        case("no largest row", builds=panel(render_queue(), largest=[LARGEST]), absent=("largest",)),
        case("junk jobs skipped", line=F_RUN, builds=panel(junk_jobs()), order=("alpha · Coord-a", "10:00"),
             before=(D_Q1, D_Q2)),
        case("junk classes skipped", line=F_RUN, builds=panel({**render_queue(),
                                                               "classes": ["junk", None, *render_queue()["classes"]]})),
        case("no slot names", builds=render_snapshot()["builds"],
             absent=("slot0", "slot1", "slot2", "slot3", "slots")),
    ]


def builds_shown_cases():
    return [
        case("broken jobs alone", empty=True,
             builds=panel(changed(render_empty_queue(), "pre", lambda c: c.update(broken=1)))),
        case("an unreadable file alone", empty=True, builds=panel({**render_empty_queue(), "unknown": 1})),
        *(case(f"nothing active, queue {state}", empty=True, builds=panel({**render_empty_queue(), "state": state}))
          for state in ("ok", "?")),
        case("a warm alone", empty=False, builds=panel(render_empty_queue(), [WARM])),
        case("a largest row alone", empty=True, builds=panel(render_empty_queue(), largest=[LARGEST])),
        case("the old list shape", empty=True, builds=panel([{"pid": 555, "since": NOW - 30, "waiting_s": 30}])),
        case("no queue", empty=True, builds=panel(None)),
    ]


class BuildsPanelTests(RenderCase):
    """render.py's BUILDS box. _builds gives the body rows (no border, no width), before render fits them to the box
    and drops what does not fit, so its rows are checked whole here; the title and its right side come from render()
    (builds_screen_cases)."""

    def setUp(self):
        super().setUp()
        self.queue = render_queue()

    def test_each_builds_row_shows_its_facts_and_colours(self):
        self.check_cases(builds_runner_cases() + builds_job_cases() + builds_shown_cases())

    def test_strip_is_running_then_queued_without_broken(self):
        strip = self.r._builds(panel(self.queue))[0]
        self.assertEqual(row_text(strip), "█" * 6)
        colours = [colour_at(strip, n) for n in range(6)]
        self.assertEqual([has(c, "green") for c in colours], [True] * 3 + [False] * 3)
        self.assertEqual([has(c, "faint") for c in colours], [False] * 3 + [True] * 3)
        self.assertFalse(any(has(c, "salmon") for c in colours))

    def test_teamslot_terminal_row_is_after_runner_and_busiest_first(self):
        queue = live(teams={"zeta": {"running": 1, "waiting": 2},
                            "tessera": {"running": 1, "waiting": 0},
                            "moot": {"running": 8, "waiting": 3},
                            "alpha": {"running": 1, "waiting": 2}})
        rows = self.r._builds(panel(queue))
        texts = [row_text(row) for row in rows]
        runner = next(i for i, text in enumerate(texts) if "budget" in text)
        self.assertEqual(texts[runner + 1], "teams  moot 8 run 3 wait  alpha 1 run 2 wait  "
                                            "zeta 1 run 2 wait  tessera 1 run 0 wait")
        self.assertWord(colour_of(rows[runner + 1], "teams"), "dim", "teams")
        box = self.r._build_box({"queue": queue}, 140, False)
        self.assertIn("teams  moot 8 run 3 wait  alpha 1 run 2 wait  zeta 1 run 2 wait  tessera 1 run 0 wait",
                      "\n".join(row_text(row) for row in box))

    def test_the_swap_bar_is_salmon_only_while_the_swap_hold_is_set_and_swap_is_known(self):
        for fields, salmon in ((dict(swap_hold=True), True), (dict(swap_hold=False), False),
                               (dict(swap_hold=True, swap=None), False)):
            with self.subTest(**fields):
                rows = self.r._builds(panel(live(**fields)))
                row = rows[self.pick([(r, row_text(r), 0) for r in rows], "budget")]
                at = row_text(row).index("swap")
                self.assertEqual(any(has(colour_at(row, n), "salmon") for n in range(at, len(row_text(row)))),
                                 salmon)

    def test_a_runner_without_load_fields_renders_and_they_are_never_read(self):
        bare = {k: v for k, v in render_runner().items() if k not in ("load", "load_max", "load_hold")}
        nones = render_runner(load=None, load_max=None, load_hold=None)
        for runner in (bare, nones, NoLoadRunner(bare), NoLoadRunner(render_runner())):
            with self.subTest(runner=dict(runner)):
                queue = {**self.queue, "runner": runner}
                self.assertIn("budget", "\n".join(row_text(row) for row in self.r._builds(panel(queue))))
                snap = copy.deepcopy(self.snap)
                snap["builds"]["queue"] = queue
                self.assertIn("BUILDS", "\n".join(row_text(r) for r in self.r.render(snap, 120)))

    def test_env_and_command_never_reach_the_screen_at_120_or_80_columns(self):
        snap = render_snapshot()
        jobs = [job for c in snap["builds"]["queue"]["classes"] for job in c["running"] + c["queued"]]
        for job in jobs:
            job.update(env={"ZONE_TOKEN": "env-marker-4417"}, command="make zone-test-one DIR=cmd-marker-9021")
        for width in (120, 80):
            text = self.screen(snap, width)
            self.assertNotIn("env-marker-4417", text, width)
            self.assertNotIn("cmd-marker-9021", text, width)


def box_span(texts, title):
    """(top row, bottom row, left column, right column) of the first box titled `title`."""
    y, x0, x1 = find_box(texts, title)
    for bottom in range(y + 1, len(texts)):
        if texts[bottom][x0:x0 + 1] == "╰":
            return y, bottom, x0, x1
    raise AssertionError(f"the box {title!r} never closes:\n" + "\n".join(texts))


def has_box(texts, title):
    try:
        find_box(texts, title)
    except AssertionError:
        return False
    return True


def quiet_messages():
    """A team's messages with nothing in the log: its box is the from and to rows."""
    return {"hourly": [0] * 24, "last_hour": 0, "top_senders": [], "top_recipients": [], "broadcasts_today": 0,
            "queued": 0, "held": 0, "delivered_today": 0, "last": [], "by_target": {}, "max_id": 0}


def plain_team(name, sessions, disk=None):
    """An up team with `sessions` plain lane sessions: its box is 4 rows plus one per session."""
    return {"name": name, "manifest": f"/m/{name}.toml", "home": f"/t/{name}/team", "root": f"/t/{name}",
            "state": "up", "heartbeat_age_s": 5, "cap": 2, "running": sessions, "lanes_running": 0,
            "mail_waiting": 0, "msgs_last_hour": 0, "free_gb": 300.0, "messages": quiet_messages(), "disk": disk,
            "sessions": [render_session(name, f"k{n}", f"{name}-s{n}", "lane") for n in range(sessions)]}


def plain_snapshot(teams, largest=()):
    return {"version": 1, "at": NOW, "took_s": 0.1, "errors": [], "volume": {"free_gb": 300.0}, "teams": teams,
            "builds": {"queue": render_empty_queue(), "warms": [], "largest": list(largest), "procs": {}},
            "disk_at": NOW - 600, "alerts": []}


class RenderMasonryTests(RenderCase):
    """deck-fixes item 1: at 180 columns each team box goes at the foot of the shorter column, the left on a tie."""

    def test_at_180_each_box_goes_under_the_shorter_column_and_under_180_one_column_is_unchanged(self):
        # Box heights 10, 4, 4, 4 (4 is the shortest a team box can be): the left column takes the 10, and the
        # right column, shorter until it reaches 12, takes the other three, as the contract's 10, 3, 3, 3 does.
        snap = plain_snapshot([plain_team("tall", 6), plain_team("m2", 0), plain_team("m3", 0), plain_team("m4", 0)])
        titles = ("tall · 6 sessions", "m2 · 0 sessions", "m3 · 0 sessions", "m4 · 0 sessions")
        texts = self.texts(snap, 180)
        self.assertEqual(broken_boxes(texts), [])
        spans = [box_span(texts, title) for title in titles]
        self.assertEqual([y1 - y0 + 1 for y0, y1, _, _ in spans], [10, 4, 4, 4], "\n".join(texts))
        box_width = (180 - 54 - 1) // 2
        self.assertEqual([x0 for _, _, x0, _ in spans], [0] + [box_width + 1] * 3, "\n".join(texts))
        self.assertEqual(spans[1][0], spans[0][0], "\n".join(texts))
        for above, below in zip(spans[1:], spans[2:]):
            self.assertEqual(below[0], above[1] + 1, "no blank row between stacked boxes:\n" + "\n".join(texts))
        for i, a in enumerate(spans):
            for b in spans[i + 1:]:
                apart = a[1] < b[0] or b[1] < a[0] or a[3] < b[2] or b[3] < a[2]
                self.assertTrue(apart, f"{a} overlaps {b}:\n" + "\n".join(texts))
        texts = self.texts(snap, 150)
        spans = [box_span(texts, title) for title in titles]
        self.assertEqual([(x0, x1) for _, _, x0, x1 in spans], [(0, 150 - 54 - 1)] * 4, "\n".join(texts))
        for above, below in zip(spans, spans[1:]):
            self.assertEqual(below[0], above[1] + 1, "\n".join(texts))


class RenderBudgetUsedTests(RenderCase):
    """deck-fixes item 2: the BUILDS used budget is the nearest whole number, halves up; its gauge is a six-cell
    eighth-block bar of the unrounded value (deck-motion B2)."""

    def budget_body(self, used):
        snap = copy.deepcopy(self.snap)
        snap["builds"] = {"queue": {**render_empty_queue(), "runner": render_runner(used=used, budget=6)},
                          "warms": [], "largest": [], "procs": {}}
        return next(body for body in box_bodies(self.texts(snap), "BUILDS · queue") if "budget" in body)

    def test_the_used_budget_is_rounded_halves_up_and_a_missing_one_is_a_question_mark(self):
        # 6 cells are 48 eighths: 5.00926/6 is 40, 3.5/6 is 28, 2.5/6 is 20.
        for used, shown, bar in ((5.00926, "5/6", "█████ "), (3.5, "4/6", "███▌  "), (2.5, "3/6", "██▌   "),
                                 (None, "?/6", None)):
            with self.subTest(used=used):
                body = self.budget_body(used)
                gauge = re.search(r"budget (\?|▕.{6}▏) (\S+)   swap", body)
                self.assertIsNotNone(gauge, body)
                self.assertEqual(gauge[2], shown, body)
                self.assertEqual(gauge[1], "?" if bar is None else f"▕{bar}▏", body)


DISK_TEAMS = ("moot", "codegraph", "aimodel", "forge", "bench", "codeteam", "fulcrum", "nagatha")
DISK_PARTS = {"node_modules": 12.3, "target": 8.8, ".codegraph": 1.2, "scratchpad": 0.4}


def disk_fleet_snapshot():
    """The live shape of item 3: 8 up teams, each measured with 5 worktrees whose build parts wrap onto a second
    row, and 3 sessions per team so the team column is taller than any screen; the cursor's team is moot."""
    teams = []
    for i, name in enumerate(DISK_TEAMS):
        worktrees = [{"path": f"/t/{name}/{name[:5]}-wt{n}", "size_gb": 50.0 - n, "parts": dict(DISK_PARTS)}
                     for n in range(5)]
        teams.append(plain_team(name, 3, {"size_gb": 400.0 - 40 * i, "worktrees": worktrees}))
    return plain_snapshot(teams, [{"path": "/t/moot/moot-wt0", "part": "node_modules", "size_gb": 12.3},
                                  {"path": "/t/forge/forge-wt0", "part": "target", "size_gb": 8.8}])


def disk_room(texts):
    """The rows the screen leaves for DISK under the log box: from the row after the log's bottom border to the row
    above the key line (the screen has no alerts)."""
    return len(texts) - 1 - (box_span(texts, "log · ")[1] + 1)


def disk_names(bodies):
    """The team names of the DISK rows: the rows that start at the box's first column, other than `largest`."""
    return [body.split()[0] for body in bodies if body and not body.startswith((" ", "largest"))]


def disk_order_fixture():
    """(teams, snapshot) for _disk: beta (200G, 2 one-row worktrees) listed before alpha (300G, 6 worktrees, the
    first with every WRAP_PARTS so it wraps, the rest one row each), then gamma, not measured; 3 largest rows."""
    def worktree(path, parts):
        return {"path": path, "size_gb": 10.0, "parts": parts}

    teams = [{"name": "beta", "disk": {"size_gb": 200.0, "worktrees": [worktree("/t/b/b-wt0", {"target": 3.0}),
                                                                       worktree("/t/b/b-wt1", {"target": 2.0})]}},
             {"name": "alpha", "disk": {"size_gb": 300.0, "worktrees": [worktree("/t/a/a-wt0", dict(WRAP_PARTS))] + [
                 worktree(f"/t/a/a-wt{n}", {"target": 1.0}) for n in range(1, 6)]}},
             {"name": "gamma", "disk": None}]
    largest = [{"path": f"/t/a/a-wt{n}", "part": "target", "size_gb": 9.0 - n} for n in range(3)]
    return teams, {"volume": {"free_gb": 300.0}, "builds": {"largest": largest}, "disk_at": NOW - 600}


def cells(row):
    """Each cell of a row as (character, colour), so two rows compare equal only in text and colour alike."""
    return [(ch, colour) for text, colour in row for ch in text]


class RenderDiskEveryTeamTests(RenderCase):
    """deck-fixes item 3: DISK lists every team of the snapshot and, at a fixed height, fits the room left for it."""

    def test_an_unmeasured_team_follows_the_measured_ones_as_not_measured_yet(self):
        rows = self.rows()
        box = self.box(rows, "DISK")
        text = "\n".join(t for _, t, _ in box)
        self.assertInOrder(text, "gamma", "95.0G", "alpha", "80.0G", "beta", "not measured yet")
        row, line, x0 = self.line(box, "beta")
        self.assertEqual(line.index("beta"), self.line(box, "gamma")[1].index("gamma"), text)
        self.assertWord(colour_of(row, "not measured yet", x0), "dim", "not measured yet")
        self.assertEqual(sorted(disk_blocks(box_bodies(self.texts(), "DISK"))), ["wt", "wt2"], text)

    def test_disk_shows_every_team_as_not_measured_yet_when_none_is_measured(self):
        snap = copy.deepcopy(self.snap)
        for t in snap["teams"]:
            t["disk"] = None
        snap["builds"]["largest"] = []
        snap["disk_at"] = None
        texts = self.texts(snap)
        self.assertTrue(has_box(texts, "DISK"), "\n".join(texts))
        bodies = box_bodies(texts, "DISK")
        self.assertEqual(disk_names(bodies), ["alpha", "beta", "gamma"], bodies)
        self.assertEqual(len(bodies), 3, bodies)
        self.assertEqual([b for b in bodies if "not measured yet" not in b], [], bodies)
        self.assertInOrder(texts[find_box(texts, "DISK")[0]], "DISK", "300G free", "? ago")

    def test_at_a_fixed_height_disk_fits_the_room_left_team_rows_last_and_without_one_every_worktree_shows(self):
        snap = disk_fleet_snapshot()
        whole = [f"{p} {DISK_PARTS[p]:.1f}G" for p in sorted(DISK_PARTS, key=lambda p: -DISK_PARTS[p])]
        texts = self.texts(snap, 120, height=60)
        self.assertTrue(has_box(texts, "DISK"), "\n".join(texts))
        bodies = box_bodies(texts, "DISK")
        self.assertEqual(disk_names(bodies), list(DISK_TEAMS), bodies)
        self.assertEqual([b for b in bodies if re.search(r"\+\d", b)], [], "no +n on a DISK row")
        self.assertEqual({tail: parts for tail, (_, parts) in disk_blocks(bodies).items() if parts != whole}, {},
                         "a worktree is whole or left out")
        # The room DISK has at each height, measured from the screen: the panels above it keep today's layout.
        rooms = {}
        for height in range(60, 20, -1):
            texts = self.texts(snap, 120, height=height)
            self.assertEqual(len(texts), height)
            rooms[disk_room(texts)] = texts
            if min(rooms) < 9:
                break
        # Ten rows hold the 8 team rows and the borders and nothing more; nine cannot hold them.
        self.assertIn(10, rooms)
        self.assertIn(9, rooms)
        bodies = box_bodies(rooms[10], "DISK")
        self.assertEqual(bodies, [b for b in bodies if not b.startswith(" ")], "no worktree rows")
        self.assertEqual(disk_names(bodies), list(DISK_TEAMS), bodies)
        self.assertEqual(len(bodies), len(DISK_TEAMS), bodies)
        self.assertFalse(has_box(rooms[9], "DISK"), "\n".join(rooms[9]))
        tails = {f"{name[:5]}-wt{n}" for name in DISK_TEAMS for n in range(5)}
        blocks = disk_blocks(box_bodies(self.texts(snap, 120), "DISK"))
        self.assertEqual(set(blocks), tails)
        self.assertEqual({tail: parts for tail, (_, parts) in blocks.items() if parts != whole}, {})

    def test_disk_takes_the_first_layout_that_fits_the_room_k_5_to_1_then_largest_cut_then_team_rows(self):
        # alpha (300G) has 6 worktrees, a-wt0 wrapped over 5 rows and the rest one row each; beta (200G) has 2
        # one-row worktrees; gamma is not measured. Rows with borders: k=5 19, k=4 18, k=3 17, k=2 16, k=1 14;
        # then k=1 with 2, 1, 0 largest rows at 13, 12, 11; team rows only from 10 down to 5; nothing below.
        teams, snap = disk_order_fixture()
        alpha = [f"a-wt{n}" for n in range(5)]
        beta = ["b-wt0", "b-wt1"]
        wrapped = [f"{p} {WRAP_PARTS[p]:.1f}G" for p in sorted(WRAP_PARTS, key=lambda p: -WRAP_PARTS[p])]
        largest = [f"largest {9.0 - n:.1f}G target a-wt{n}" for n in range(3)]
        expected = {19: (5, 2, 3), 18: (4, 2, 3), 17: (3, 2, 3), 16: (2, 2, 3), 15: (1, 1, 3), 14: (1, 1, 3),
                    13: (1, 1, 2), 12: (1, 1, 1), 11: (1, 1, 0), **{room: (0, 0, 0) for room in range(5, 11)}}
        for room in [float("inf"), 40, 20, *range(19, -1, -1)]:
            with self.subTest(room=room):
                texts = [row_text(row) for row in self.r._disk(teams, snap, NOW, 53, room)]
                if room < 5:
                    self.assertEqual(texts, [])
                    continue
                k_alpha, k_beta, n_largest = expected.get(room, (5, 2, 3))
                self.assertLessEqual(len(texts), room)
                bodies = box_bodies(texts, "DISK")
                self.assertEqual(disk_names(bodies), ["alpha", "beta", "gamma"], bodies)
                blocks = disk_blocks(bodies)
                self.assertEqual(list(blocks), alpha[:k_alpha] + beta[:k_beta], bodies)
                if k_alpha:
                    self.assertEqual(blocks["a-wt0"][1], wrapped, "a wrapped worktree keeps every part row")
                self.assertEqual([b for b in bodies if b.startswith("largest")], largest[:n_largest], bodies)
                self.assertEqual(len(texts), 3 + k_alpha + 4 * (k_alpha > 0) + k_beta + n_largest + 2, bodies)

    def test_disk_fitting_its_room_leaves_the_focus_agents_builds_and_log_as_they_are_without_worktrees(self):
        snap = disk_fleet_snapshot()
        snap["builds"]["queue"] = render_queue()
        snap["teams"][0]["sessions"][0]["agents"] = [render_agent("a1"), render_agent("a2", started=NOW - 300)]
        bare = copy.deepcopy(snap)
        for t in bare["teams"]:
            t["disk"]["worktrees"] = []
        shown = {}
        # The floor of 52 leaves DISK room under the focus box's tools and turns rows (deck-motion B3-B5).
        for height in range(200, 51, -2):
            with self.subTest(height=height):
                rows, bare_rows = self.rows(snap, 120, height=height), self.rows(bare, 120, height=height)
                texts = [row_text(row) for row in rows]
                for title in ("Opus 5.5 · moot-s0", "BUILDS · queue", "log · moot", "DISK"):
                    self.assertTrue(has_box(texts, title), f"{title}\n" + "\n".join(texts))
                self.assertTrue([t for t in texts if "agents · 2 running" in t], "\n".join(texts))
                log_bottom = box_span(texts, "log · ")[1]
                self.assertEqual([cells(row) for row in rows[:log_bottom + 1]],
                                 [cells(row) for row in bare_rows[:log_bottom + 1]])
                # The team column beside DISK, down to the bare screen's key line (a screen ends where its
                # columns end, so the bare one is shorter where DISK was the longer column).
                end = min(len(rows), len(bare_rows)) - 1
                self.assertEqual([cells(row)[:66] for row in rows[:end]],
                                 [cells(row)[:66] for row in bare_rows[:end]])
                shown[height] = len(disk_blocks(box_bodies(texts, "DISK")))
        # Not vacuous: the worktree screens differ from the bare ones in DISK, all 40 worktrees at the tallest
        # heights and fewer, then none, as the room shrinks.
        self.assertEqual(shown[200], 40, shown)
        self.assertIn(0, shown.values(), shown)
        self.assertTrue([n for n in shown.values() if 0 < n < 40], shown)


def broadcasts(snap):
    """The moot shape of item 6: alpha has 289 waiting, 287 of them broadcasts. Sess-A waits on 14, 12 of them
    broadcasts, its mail 5m old and its oldest message 2h30m; Sess-B waits on 12 broadcasts only."""
    alpha = a_team(snap, "alpha")
    alpha.update(mail_waiting=289, broadcasts_waiting=287)
    alpha["sessions"] = [
        render_session("alpha", "sa", "Sess-A", "lane",
                       mail={"waiting": 14, "broadcasts": 12, "held": 0, "delivered_today": 4,
                             "oldest_mail_s": 300, "oldest_waiting_s": 9000}),
        render_session("alpha", "sb", "Sess-B", "lane",
                       mail={"waiting": 12, "broadcasts": 12, "held": 0, "delivered_today": 4,
                             "oldest_mail_s": None, "oldest_waiting_s": 9000})]


def broadcast_snapshot():
    snap = render_snapshot()
    broadcasts(snap)
    return snap


class RenderBroadcastTests(RenderCase):
    """deck-fixes item 6, render half: undelivered broadcasts show as `◎n` apart from mail (broadcast_cases)."""

    def test_a_snapshot_without_broadcast_fields_shows_no_ring(self):
        for width in sorted({30, 80, 120, 180, *BUDGET_WIDTHS}):
            for cursor in range(4):
                with self.subTest(width=width, cursor=cursor):
                    screen = self.screen(width=width, cursor=cursor)
                    self.assertNotIn("◎", screen)


if __name__ == "__main__":
    unittest.main()
