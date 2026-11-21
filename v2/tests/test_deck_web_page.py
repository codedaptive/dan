"""The deck's browser page (v2/codeteam2/deck/web): its ES modules run under node, and the real web folder served
by build_server. Every case needs node or a socket, so every class is integration (rule 11) and skips without
node. Expected facts are copied by hand from v2/tests/deck_golden_120.txt, the terminal screen of the same
fixture (deck_support.render_snapshot) at 120 columns."""
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from conftest import integration_only

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import (BASE_UI, JS, NODE, WEB, Elements, call_js, classes, needs_node,  # noqa: E402
                          render_agent, render_snapshot, snapshot)

# Box-drawing and block characters the terminal draws with; the page draws bars and boxes with CSS or SVG.
TERMINAL_GLYPHS = "╭╮╰╯│─▰▱▮▯█▁▂▃▄▅▆▇▏▎▍▌▋▊▉"


@integration_only
@needs_node
class ModuleTests(unittest.TestCase):
    def test_every_module_passes_node_check(self):
        files = sorted(JS.glob("*.js"))
        for name in ("main.js", "deck.js", "keys.js", "visible.js"):
            self.assertIn(JS / name, files)
        for path in files:
            with self.subTest(path.name):
                done = subprocess.run([NODE, "--check", str(path)], capture_output=True, text=True, timeout=60)
                self.assertEqual(done.returncode, 0, done.stderr)


class DeckCase(unittest.TestCase):
    """Helpers over one renderDeck page: its panels by data-panel, rows by their text, session rows by data-id."""

    def render(self, snap=None, **ui):
        markup = call_js("deck.js", "renderDeck", snap or snapshot(), {**BASE_UI, **ui})
        return markup, Elements(markup).found

    def panel(self, els, name):
        hits = [el for el in els if el["attrs"].get("data-panel") == name]
        self.assertTrue(hits, f"no data-panel={name!r}")
        return hits[0]

    def inside(self, els, outer):
        end = outer["start"] + len(outer["markup"])
        return [el for el in els if outer["start"] <= el["start"] < end]

    def row_with(self, els, outer, text):
        """The smallest row element in outer whose text holds text."""
        rows = [el for el in self.inside(els, outer) if "row" in classes(el) and text in el["text"]]
        self.assertTrue(rows, f"no row with {text!r} in {outer['text']!r}")
        return min(rows, key=lambda el: len(el["markup"]))

    def session(self, els, sid):
        hits = [el for el in els if el["attrs"].get("data-id") == sid]
        self.assertEqual(len(hits), 1, sid)
        return hits[0]

    def assertFacts(self, el, *facts):
        """Each fact appears in el's text as a whole token: no letter or digit right before or after it, so
        "1 running" does not pass on "11 running" (Orc-Codeteam-jj #4553)."""
        for fact in facts:
            with self.subTest(fact):
                self.assertRegex(el["text"], rf"(?<![0-9A-Za-z]){re.escape(fact)}(?![0-9A-Za-z])")


@integration_only
@needs_node
class RenderDeckTests(DeckCase):
    """renderDeck over the golden fixture, cursor on Orc-Alpha, motion off. Each fact is looked for in its own panel."""

    @classmethod
    def setUpClass(cls):
        cls.markup = call_js("deck.js", "renderDeck", snapshot(), BASE_UI)
        cls.els = Elements(cls.markup).found

    def test_panels(self):
        # (panel, the text of the row in it to look in or None for the whole panel, facts, markup it holds)
        rows = [
            ("header", None, ("CODETEAM DECK", "1 UP", "2 HALTED", "1 LANES WORKING", "2 ALERTS", "15:00"), ()),
            ("legend", None, ("orc", "designer", "guard", "lane", "crew", "working", "between turns", "idle", "done",
                              "blocked"), ()),
            ("fleet", None, ("FLEET", "3 teams", "alpha", "beta", "gamma", "1/2", "down", "halted", "loop off", "7/h",
                             "300G free", "all beating"), ('class="pips"',)),
            ("team:alpha", None, ("3 sessions", "loop 5s", "1/2 lanes", "$9.60 today", "7/h", "Orc-Alpha", "Coord-a",
                                  "Coord-b"), ('class="pips"', '<svg class="spark"')),
            ("team:beta", None, ("1 session", "down", "Kong", "$? today"), ()),
            ("halted", "beta", ("down", "loop off never started"), ()),
            ("halted", "gamma", ("halted", "loop off 2h14m", "3 waiting"), ()),
            ("focus", None, ("Opus 5.5", "Orc-Alpha", "between", "10m", "high", "role orc", "alpha", "42%",
                             "420k/1.0M", "⟲2", "$3.20 session", "$10.10 seat today", "warm", "20m left", "hit 90%",
                             "tools read", "0 waiting", "↓4 today", "oldest –", "flags none"), ()),
            ("builds", None, ("BUILDS", "6 jobs", "3 running", "3 queued", "3/6", "50%", "full 1/1", "post 0/2",
                              "pre 0/2", "dev 2/∞", "f-run", "10:00", "cost 4.0", "d-run2", "pid gone", "held warm",
                              "d-q1", "wait 3m", "waits 24h", "med 2m", "max 10m", "warm held 1m wt2"), ()),
            ("log", None, ("log", "alpha", "14:59:00", "Orc-Alpha", "Coord-a", "REQUEST", "Stranger", "NOTE", "↓9",
                           "held 2", "queued 2", "bcast 1", "from Orc-Alpha 5 Coord-a 3", "to Coord-a 4"), ()),
            ("disk", None, ("DISK", "gamma", "95.0G", "alpha", "80.0G", "wt 40.0G", "cargo-target 12.0G", "wt2 6.0G",
                            "target 2.0G", "beta", "not measured yet", "largest 12.0G cargo-target wt", "300G free",
                            "10m ago"), ()),
            ("alerts", None, ("ALERTS", "newest first", "14:59", "build output 12.0 GB", "14:57",
                              "Coord-a blocked for 3 min"), ()),
            ("keys", None, ("j k move", "expand", "a all agents", "t team agents", "f team filter", "d disk now"), ()),
        ]
        for name, row, facts, markup in rows:
            with self.subTest(name, row=row):
                el = self.panel(self.els, name)
                if row:
                    el = self.row_with(self.els, el, row)
                self.assertFacts(el, *facts)
                for part in markup:
                    self.assertIn(part, el["markup"])

    def test_session_rows(self):
        # (id, facts from the golden row, state glyph and its colour, name colour by role, its context bar or None)
        for sid, facts, glyph, glyph_colour, role_colour, bar in (
                ("alpha/orc", ("Orc-Alpha", "10m", "42%", "$3.20"), "◐", "c-sky", "c-coral",
                 r'<span class="bar ctx"><i class="bg-orange" style="width:42\.00%">'),
                ("alpha/a", ("Coord-a", "3m", "85%", "$3.20", "blocked"), "■", "c-salmon", "c-blue", None),
                ("alpha/b", ("Coord-b", "1m", "60%", "$3.20", "typing"), "○", "c-dim", "c-blue", None),
                ("beta/kong", ("Kong", "?", "$?"), "?", "c-amber", "c-teal", None)):
            with self.subTest(sid):
                el = self.session(self.els, sid)
                self.assertFacts(el, *facts)
                inner = self.inside(self.els, el)
                self.assertTrue(any(x["text"] == glyph and glyph_colour in classes(x) for x in inner), el["markup"])
                self.assertTrue(any(x["text"] == facts[0] and role_colour in classes(x) for x in inner), el["markup"])
                if bar:
                    self.assertRegex(el["markup"], bar)

    def test_builds_strip_is_three_running_then_three_queued(self):
        strip = re.search(r'<span class="strip">(.*?)</span>', self.panel(self.els, "builds")["markup"])
        self.assertEqual(re.findall(r'<i class="bg-(\w+)', strip.group(1)), ["green"] * 3 + ["faint"] * 3)

    def test_alerts_newest_first(self):
        text = self.panel(self.els, "alerts")["text"]
        self.assertLess(text.index("build output 12.0 GB"), text.index("Coord-a blocked for 3 min"))

    def test_no_terminal_box_or_block_characters(self):
        self.assertEqual([c for c in TERMINAL_GLYPHS if c in self.markup], [])


@integration_only
@needs_node
class RenderDeckChangesTests(DeckCase):
    """renderDeck over the golden fixture changed, or with another ui."""

    def test_agents_panel(self):
        kong = render_agent("k1", description="guard the review", finished=True)
        # (case, an agent for beta's Kong or None, ui, facts of the agents panel or None for no panel, text it lacks)
        rows = [
            ("follows the cursor: Orc-Alpha has no subagents", None, {}, None, None),
            ("all agents", None, {"allAgents": True},
             ("1 running", "2 total", "all sessions", "baseline tests", "port the parser", "Coord-a"), None),
            ("team agents: the cursor's team only", kong, {"teamAgents": True},
             ("1 running", "2 total", "team alpha", "baseline tests", "port the parser", "Coord-a"),
             "guard the review"),
            ("all agents: every team's", kong, {"allAgents": True},
             ("1 running", "3 total", "all sessions", "guard the review", "Kong"), None),
        ]
        for case, agent, ui, facts, lacks in rows:
            with self.subTest(case):
                snap = snapshot()
                if agent:
                    next(s for t in snap["teams"] if t["name"] == "beta" for s in t["sessions"])["agents"] = [agent]
                _, els = self.render(snap, **ui)
                panels = [el for el in els if el["attrs"].get("data-panel") == "agents"]
                if facts is None:
                    self.assertEqual(panels, [])
                    continue
                self.assertFacts(self.panel(els, "agents"), *facts)
                if lacks:
                    self.assertNotIn(lacks, self.panel(els, "agents")["text"])

    def test_names_are_escaped(self):
        snap = snapshot()
        snap["teams"][0]["sessions"][0]["name"] = "<b>x</b>"
        markup, _ = self.render(snap)
        self.assertNotIn("<b>x</b>", markup)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", markup)

    def test_lanes_pips_round_half_to_even(self):
        # 1 of 4 lanes in the team box's 10 cells is 2.5 cells; render._pips rounds half to even: 2 cells, 20%.
        snap = snapshot()
        snap["teams"][0].update(lanes_running=1, cap=4)
        _, els = self.render(snap)
        self.assertIn('<span class="pips" style="--cells:10"><i class="bg-blue" style="width:20.00%">',
                      self.panel(els, "team:alpha")["markup"])

    def test_long_row_wraps_or_carries_its_text(self):
        def short_mail(snap):
            snap["teams"][0]["sessions"][1]["mail"]["broadcasts"] = 0

        def many_parts(snap):
            snap["teams"][0]["disk"]["worktrees"][0]["parts"] = {"cargo-target": 12.0, "node_modules": 9.0,
                                                                 ".codegraph": 3.0, "target": 1.0}

        # (case, change to the fixture, ui, panel, the text of the long row)
        rows = [("a long mail line", short_mail, {"cursor": 1}, "focus", "held 2"),
                ("a disk worktree with many parts", many_parts, {}, "disk", "target 1.0G")]
        for case, change, ui, name, text in rows:
            with self.subTest(case):
                snap = snapshot()
                change(snap)
                _, els = self.render(snap, **ui)
                row = self.row_with(els, self.panel(els, name), text)
                self.assertTrue("wrap" in classes(row) or text in (row["attrs"].get("title") or ""), row["markup"])

    @staticmethod
    def motion_snapshot():
        """Coord-b working (so its glyph breathes); with all agents Coord-a's running one flows; message 9 arrived."""
        snap = snapshot()
        snap["teams"][0]["sessions"][2]["herdr"]["status"] = "working"
        return snap

    def test_motion(self):
        # (motion, pulse texts, sweeps, flows, what flashed: a session's data-id or a log line's time)
        rows = [(False, [], 0, 0, set()), (True, ["●"], 3, 1, {"alpha/a", "14:59:00"})]
        for motion, pulses, sweeps, flows, flashed in rows:
            with self.subTest(motion=motion):
                _, els = self.render(self.motion_snapshot(), allAgents=True, flash=[["alpha", 9]], motion=motion)
                found = {name: [el for el in els if name in classes(el)]
                         for name in ("pulse", "sweep", "flash", "flow")}
                self.assertEqual([el["text"] for el in found["pulse"]], pulses)
                self.assertTrue(all(el["start"] > self.session(els, "alpha/b")["start"] for el in found["pulse"]))
                self.assertEqual(len(found["sweep"]), sweeps)
                self.assertEqual(len(found["flow"]), flows)
                self.assertEqual({el["attrs"].get("data-id") or el["text"][:8] for el in found["flash"]}, flashed)


@integration_only
@needs_node
class TwoColumnTests(DeckCase):
    def test_middle_has_two_columns_with_all_panels(self):
        _, els = self.render()
        middle = next(el for el in els if el["tag"] == "main" and "middle" in classes(el))
        inside = [el for el in self.inside(els, middle) if el is not middle]
        direct = sorted((el for el in inside if not any(
            parent is not el and parent["start"] < el["start"]
            and el["start"] < parent["start"] + len(parent["markup"])
            for parent in inside)), key=lambda el: el["start"])
        self.assertEqual([(el["tag"], classes(el)) for el in direct],
                         [("div", ["col"]), ("div", ["col"])])
        for col, first in zip(direct, ("team:alpha", "focus")):
            panels = sorted((el for el in self.inside(els, col) if "data-panel" in el["attrs"]),
                            key=lambda el: el["start"])
            self.assertTrue(panels)
            self.assertEqual(panels[0]["attrs"]["data-panel"], first)
        names = [el["attrs"]["data-panel"] for el in inside if "data-panel" in el["attrs"]]
        for name in ("team:alpha", "team:beta", "halted", "focus", "log", "builds", "disk"):
            self.assertEqual(names.count(name), 1, name)
        self.assertEqual([name for el in els for name in classes(el) if name in ("dock", "tcol", "teams")], [])

    def test_fixture_places_teams_left_details_right_and_spills_builds_left(self):
        # The team list runs out first, so BUILDS spills into the left column. By hand, in rows: alpha 5.5 left,
        # focus 9.5 right, beta 3.5 and halted 3.5 left (12.5), log 5.5 right (15), BUILDS left, DISK right.
        _, els = self.render()
        cols = sorted((el for el in els if el["tag"] == "div" and classes(el) == ["col"]), key=lambda el: el["start"])
        order = [[el["attrs"]["data-panel"] for el in sorted(self.inside(els, col), key=lambda el: el["start"])
                  if "data-panel" in el["attrs"]] for col in cols]
        self.assertEqual(order, [["team:alpha", "team:beta", "halted", "builds"], ["focus", "log", "disk"]])


@integration_only
@needs_node
class HandleKeyTests(unittest.TestCase):
    def test_handle_key(self):
        # (key, ui before, what the result shows: "action", else a field of its ui)
        rows = [
            ("j", {}, {"cursor": 1}), ("j", {"cursor": 3}, {"cursor": 3}),
            ("ArrowDown", {}, {"cursor": 1}), ("ArrowDown", {"cursor": 3}, {"cursor": 3}),
            ("k", {"cursor": 2}, {"cursor": 1}), ("k", {}, {"cursor": 0}),
            ("ArrowUp", {"cursor": 2}, {"cursor": 1}), ("ArrowUp", {}, {"cursor": 0}),
            ("Enter", {"cursor": 1}, {"expanded": ["alpha/a"]}),
            ("Enter", {"cursor": 1, "expanded": ["alpha/a"]}, {"expanded": []}),
            ("a", {}, {"allAgents": True}), ("a", {"allAgents": True}, {"allAgents": False}),
            # Bob, Q-deck-t (b), 2026-11-16: t shows the team's agents; shift-T (D528's key) does nothing now.
            ("t", {}, {"teamAgents": True}), ("t", {"teamAgents": True}, {"teamAgents": False}),
            ("T", {}, {"teamAgents": False}),
            ("t", {"allAgents": True}, {"teamAgents": True, "allAgents": False}),
            ("a", {"teamAgents": True}, {"allAgents": True, "teamAgents": False}),
            ("t", {"teamFilter": "beta"}, {"teamFilter": "beta"}),
            ("f", {"teamFilter": None, "cursor": 2}, {"teamFilter": "alpha", "cursor": 0}),
            ("f", {"teamFilter": "alpha", "cursor": 0}, {"teamFilter": "beta", "cursor": 0}),
            ("f", {"teamFilter": "beta", "cursor": 0}, {"teamFilter": "gamma", "cursor": 0}),
            ("f", {"teamFilter": "gamma", "cursor": 0}, {"teamFilter": None, "cursor": 0}),
            ("d", {}, {"action": "disk-now"}),
        ] + [(key, {"cursor": 1}, {"action": None, "cursor": 1}) for key in ("x", "q", "Escape")]
        for key, ui, shows in rows:
            with self.subTest(key=key, ui=ui):
                result = call_js("keys.js", "handleKey", key, {**BASE_UI, **ui}, snapshot())
                got = {name: result["action"] if name == "action" else result["ui"][name] for name in shows}
                # The types too, so 1 never stands in for True.
                self.assertEqual({k: (v, type(v)) for k, v in got.items()},
                                 {k: (v, type(v)) for k, v in shows.items()})

    def test_input_is_not_mutated(self):
        script = (f"import {{ handleKey }} from {json.dumps((JS / 'keys.js').as_uri())};\n"
                  f"const snap = {json.dumps(snapshot())};\n"
                  f"const ui = {json.dumps(BASE_UI)};\n"
                  "const before = JSON.stringify(ui);\n"
                  "for (const key of ['j', 'k', 'Enter', 'a', 'T', 't', 'd']) handleKey(key, ui, snap);\n"
                  "process.stdout.write(JSON.stringify(JSON.stringify(ui) === before));\n")
        done = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True,
                              timeout=60)
        self.assertEqual(done.stdout, "true", done.stderr)


@integration_only
@needs_node
class VisibleTests(unittest.TestCase):
    def test_visible_matches_render_visible(self):
        from codeteam2.deck import render
        for team_filter, expected in ((None, ["alpha/orc", "alpha/a", "alpha/b", "beta/kong"]),
                                      ("beta", ["beta/kong"])):
            with self.subTest(team_filter=team_filter):
                self.assertEqual([sid for sid, _, _ in render.visible(snapshot(), team_filter)], expected)
                self.assertEqual([row["id"] for row in call_js("visible.js", "visible", snapshot(), team_filter)],
                                 expected)


class FakeCollector:
    def latest(self, now=None):
        return render_snapshot(), []

    def disk_now(self):
        raise AssertionError("the page test never presses disk-now")


@integration_only
@needs_node
class ServedPageTests(unittest.TestCase):
    """The real web folder through build_server on 127.0.0.1, port 0, motion off."""

    def setUp(self):
        from codeteam2.deck.server.build_server import build_server

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"CODETEAM_DECK_LOG": str(Path(tmp.name) / "deck.log")})
        env.start()
        self.addCleanup(env.stop)
        self.server = build_server(FakeCollector(), port=0, web_dir=WEB, motion_on=False, interval=2.0)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            return response.status, response.read().decode("utf-8")
        finally:
            conn.close()

    def crawl(self):
        """{path: (status, text)} for / and everything it links, followed through every JS import."""
        seen, todo = {}, ["/"]
        while todo:
            path = todo.pop()
            if path in seen:
                continue
            seen[path] = self.get(path)
            text = seen[path][1]
            if path == "/" or path.endswith(".css"):
                todo += re.findall(r'(?:href|src)="(/[^"]*)"', text)
            if path.endswith(".js"):
                base = path.rsplit("/", 1)[0]
                todo += [f"{base}/{name.removeprefix('./')}"
                         for name in re.findall(r'(?:from|import)\s*["\'](\./[^"\']+)["\']', text)]
        return seen

    def test_page_is_served_with_motion_off(self):
        status, text = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn('data-motion="off"', text)
        self.assertIn('data-interval="2.0"', text)

    def test_every_linked_asset_and_import_answers(self):
        pages = self.crawl()
        self.assertIn("/js/main.js", pages)
        self.assertIn("/js/deck.js", pages)
        self.assertTrue(any(path.endswith(".css") for path in pages))
        self.assertEqual({path: status for path, (status, _) in pages.items() if status != 200}, {})

    def test_no_external_url(self):
        for path, (_, text) in self.crawl().items():
            with self.subTest(path):
                self.assertNotRegex(text, r"https?:")
                self.assertNotRegex(text, r'(?:href|src)="//|url\(\s*["\']?//|from\s*["\']//')


if __name__ == "__main__":
    unittest.main()
