# codechi:test rit
"""Tests for dan.deck.render's render: the screen drawn from a fixture snapshot, every screen's facts and
colours (the screen tables, the *_cases functions: each row a deck_support.case, checked and reported on its own),
every width, a failed source, FLEET's wrap, sparkline, the golden screen at 120 columns (deck_golden_120.txt) and
the key line. Over 300 lines: test_each_screen_row_shows_its_facts_and_colours reads every screen table below, so
the tables stay in this file with that test.
"""
import copy
from pathlib import Path

import pytest

from dan.testing.deck import (
    BUDGET_WIDTHS, KEY_LINE, NOW, WARM, a_session, a_team, box_bodies, broken_boxes, case, chain, find_box,
    hhmm, render_empty_queue, render_messages, render_session, render_snapshot, row_text, set_flags, set_mail,
    set_session, set_team, set_volume, tall_snapshot
)
from deck_support import RenderCase
from dan.deck.render.render import render
from dan.deck.render.sparkline import sparkline


GOLDEN = Path(__file__).resolve().parent / "deck_golden_120.txt"
A3, B1 = "alpha · 3 sessions", "beta · 1 session"
FLEET3, BUILDS, LOG = "FLEET · 3 teams", "BUILDS · queue", "log · alpha"
MODEL_WORDS = ("Opus", "Sonnet", "opus", "sonnet", "high", "max", "◆", "◇", "cache", "warm", "cold")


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
    return lambda snap: snap["builds"]["queues"][0].update(fields)


def set_builds(queue, warms=()):
    return lambda snap: snap.update(builds={"queues": [{"label": "codeteam", **queue()}],
                                            "warms": list(warms), "procs": {}})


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
                                         "halted", "✉3", "300GiB free", "all beating")),
        case("fleet all beating", FLEET3, 0, colours=(("all beating", "green"),)),
        case("fleet up and down cells", FLEET3, 1,
             colours=(("● alpha", "green"), ("alpha", "bold"), ("■ beta", "salmon"))),
        case("fleet halted cell", FLEET3, 2, colours=(("halted", "salmon"),)),
        case("fleet mail on a halted team", FLEET3, 3, colours=(("✉3", "amber"),)),
        case("fleet late loop", FLEET3, 0, tweak=set_team("alpha", heartbeat_age_s=90), absent=("all beating",),
             colours=(("alpha", "salmon", "loops"),)),
        case("fleet free under 50 GiB", FLEET3, 0, tweak=set_volume(30.0), colours=(("30", "salmon"),)),
        case("fleet free unknown", FLEET3, 0, tweak=set_volume(None), regex=r"\? free"),
        case("fleet lanes over the cap", FLEET3, "3/2", tweak=set_team("alpha", lanes_running=3),
             colours=(("3/2", "salmon"),)),
        case("fleet up teams first", FLEET3, 1, order=("alpha", "beta", "gamma")),
        case("fleet by sessions running", FLEET3, 1, tweak=set_team("beta", state="up", running=5),
             order=("beta", "alpha", "gamma")),
        case("fleet title one team", "FLEET", 0, team_filter="alpha", has=("FLEET · 1 team ",), absent=("1 teams",)),
        case("fleet title three teams", "FLEET", 0, has=("FLEET · 3 teams ",)),
    ]


def team_cases():
    from dan.deck.render.sparkline import sparkline
    spark = sparkline(render_messages()["hourly"])
    badges = (("child done", chain(set_flags("Orc-Alpha", waiting_on_finished_child=True, typing=True),
                                   set_session("Orc-Alpha", draft_since=NOW - 5)),
               " child done ", "salmon bold", ("typing",)),
              ("held", chain(set_flags("Orc-Alpha", held=True),
                             set_mail("Orc-Alpha", waiting=2, held=2, oldest_waiting_s=300)),
               "held 2", "salmon", ("✉2",)),
              ("permission prompt before typing",
               chain(set_flags("Orc-Alpha", permission_prompt=True, permission_prompt_for_s=700, typing=True),
                     set_session("Orc-Alpha", prompt_since=NOW - 720, draft_since=NOW - 20)),
               "prompt 11m", "amber", ("permission", "typing")),
              ("permission prompt duration from record",
               set_session("Orc-Alpha", prompt_since=NOW - 720, flags={"permission_prompt": True}),
               "prompt 12m", "amber", ("permission",)),
              ("permission prompt first sighting before no clock",
               set_session("Orc-Alpha", prompt_first_seen=NOW - 900, prompt_since=NOW - 60, flags={}),
               " prompt 15m", "amber", ()),
              ("permission prompt first sighting only",
               set_session("Orc-Alpha", prompt_first_seen=NOW - 900, flags={}),
               " prompt 15m", "amber", ()),
              ("permission prompt before blocked",
               chain(set_status("Orc-Alpha", "blocked"),
                     set_flags("Orc-Alpha", blocked=True, blocked_for_s=180, permission_prompt=True,
                               permission_prompt_for_s=720),
                     set_session("Orc-Alpha", prompt_since=NOW - 720)),
               " prompt 12m", "amber", ("blocked",)),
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
        case("focus permission prompt before typing", lane, cursor=1,
             tweak=chain(set_flags("Coord-a", permission_prompt=True, permission_prompt_for_s=700, typing=True),
                         set_session("Coord-a", prompt_since=NOW - 720, draft_since=NOW - 20)),
             order=("permission prompt 11m", "blocked 3m", "typing")),
        case("focus permission prompt amber", lane, "permission prompt 11m", cursor=1,
             tweak=chain(set_flags("Coord-a", permission_prompt=True, permission_prompt_for_s=700),
                         set_session("Coord-a", prompt_since=NOW - 720)),
             colours=(("permission prompt 11m", "amber"),)),
        case("focus first sighting before no clock", lane, "flags", cursor=1,
             tweak=set_session("Coord-a", prompt_first_seen=NOW - 900, prompt_since=NOW - 60, flags={}),
             has=("permission prompt 15m",)),
        case("focus first sighting only", lane, "flags", cursor=1,
             tweak=set_session("Coord-a", prompt_first_seen=NOW - 900, flags={}),
             has=("permission prompt 15m",)),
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
        case("log forwarded note", LOG, "REQUEST", width=110,
             tweak=lambda snap: a_team(snap, "alpha")["messages"]["last"][0].update(note="forwarded to beta"),
             order=("REQUEST", "forwarded to beta", "check the dialog"), colours=(("forwarded to beta", "teal"),)),
        case("log failed forward note", LOG, "REQUEST", width=110,
             tweak=lambda snap: a_team(snap, "alpha")["messages"]["last"][0].update(note="forward to beta failed: refused"),
             order=("REQUEST", "forward to beta failed: refused", "check the dialog"),
             colours=(("forward to beta failed: refused", "salmon"),)),
        case("log forwarded note at narrow width", LOG, "REQUEST", width=80,
             tweak=lambda snap: a_team(snap, "alpha")["messages"]["last"][0].update(note="forwarded to beta"),
             order=("REQUEST", "forwarded to beta"), has=("forwarded to beta",),
             absent=("check the dialog on the screen now",), colours=(("forwarded to beta", "teal"),)),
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
        case("disk free space only", "DISK", absent=("alpha", "beta", "gamma", "largest", "not measured yet", "ago"),
             regex=r"(?s)^╭[^\n]*DISK[^\n]*╮\n│\s*300GiB free\s*│\n╰[^\n]*╯$"),
        case("disk title", "DISK", 0, colours=(("DISK", "blue bold"),)),
        case("disk free under 50 GiB", "DISK", "GiB free", tweak=set_volume(30.0), colours=(("30", "salmon"),)),
        case("alerts title", "ALERTS", 0, has=("newest first",), colours=(("╭", "amber"),)),
        case("alert warning", "ALERTS", "over its cap",
             order=("▲", hhmm(NOW - 60), "alpha", "alpha has 3 lanes awake over its cap of 2"),
             colours=(("▲", "amber"), (hhmm(NOW - 60), "faint"), ("alpha", "dim"), ("alpha has", "amber"))),
        case("alert red kind", "ALERTS", "blocked 3m00s", order=("▲", hhmm(NOW - 180), "alpha", "Coord-a blocked"),
             colours=(("▲", "salmon"), ("Coord-a blocked", "salmon"))),
        case("alerts newest first", "ALERTS", order=("over its cap", "blocked 3m00s")),
    ]


def builds_screen_cases():
    title_rows = [case(f"BUILDS title, {unknown} unreadable", BUILDS, 0, width=80,
                       tweak=set_queue(unknown=unknown), order=(BUILDS, "6 jobs"),
                       colours=(("╭", "green"),), absent=("unreadable", "queue ?"))
                  for unknown in (1, 0, 7)]
    return title_rows + [
        case("warm alone shows a box without queue caption", BUILDS, 0, width=80,
             tweak=set_builds(render_empty_queue, [WARM]), absent=("queue ?",)),
        case("empty queue alone, no box", None, None, width=80, tweak=set_builds(render_empty_queue),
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


class RenderDetailTests(RenderCase):

    def test_a_failed_source_shows_a_question_mark(self):
        healthy = copy.deepcopy(self.snap)
        a_team(healthy, "beta").update({"messages": render_messages(), "heartbeat_age_s": 5,
                                        "mail_waiting": 0, "msgs_last_hour": 0, "cap": 2})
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
                line = sparkline(counts)
                self.assertEqual(len(line), len(counts))
                self.assertTrue(set(line) <= set("·▁▂▃▄▅▆▇█"), line)
        self.assertEqual(sparkline([0, 0]), "··")
        self.assertEqual(sparkline(["x", None, 3]), "··█")
        self.assertEqual(sparkline([1, 5, 9])[-1], "█")

    def test_the_key_line_is_the_last_row_centred(self):
        last = self.texts()[-1]
        self.assertEqual(last.strip(), KEY_LINE)
        self.assertLessEqual(abs(len(last) - len(last.lstrip()) - (120 - len(KEY_LINE)) // 2), 1, last)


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


@pytest.mark.parametrize("row", (header_cases() + fleet_cases() + team_cases() + halted_cases() + focus_cases()
                                 + log_cases() + disk_and_alert_cases() + builds_screen_cases() + broadcast_cases()), ids=lambda row: row["name"])
def test_each_screen_row_shows_its_facts_and_colours(row):
    screen = RenderCase()
    screen.setUp()
    screen.check_case(row)


class RenderTests:
    """Whole-screen checks for the documented render promises."""

    __test__ = True

    def test_the_render_at_120_matches_the_golden_file(self):
        got = "\n".join(row_text(row) for row in render(render_snapshot(), 120)) + "\n"
        assert got == GOLDEN.read_text(encoding="utf-8")

    @pytest.mark.parametrize("label,snap,width,view,checks", list(fitting_screens()))
    def test_every_screen_fits_its_width(self, label, snap, width, view, checks):
        rows = render(snap(), width, **view)
        assert isinstance(rows, list)
        texts = [row_text(row) for row in rows]
        assert all(len(t) <= width for t in texts)
        if "boxes" in checks:
            assert broken_boxes(texts) == []
        if "fleet" in checks:
            find_box(texts, "FLEET")
            find_box(texts, "ALERTS")
        if "ring" in checks:
            assert "◎287" in "\n".join(box_bodies(texts, "FLEET"))
