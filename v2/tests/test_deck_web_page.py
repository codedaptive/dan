"""The deck's browser page (v2/codeteam2/deck/web): its ES modules run under node, and the real web folder served
by build_server. Every case needs node or a socket, so every class is integration (rule 11) and skips without
node. Expected facts are copied by hand from v2/tests/deck_golden_120.txt, the terminal screen of the same
fixture (test_deck.render_snapshot) at 120 columns."""
import html
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from conftest import integration_only

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import test_deck  # noqa: E402

WEB = Path(__file__).resolve().parent.parent / "codeteam2" / "deck" / "web"
JS = WEB / "js"
NODE = shutil.which("node")
needs_node = unittest.skipUnless(NODE, "node is not installed")
# Box-drawing and block characters the terminal draws with; the page draws bars and boxes with CSS or SVG.
TERMINAL_GLYPHS = "╭╮╰╯│─▰▱▮▯█▁▂▃▄▅▆▇▏▎▍▌▋▊▉"
BASE_UI = {"cursor": 0, "expanded": [], "allAgents": False, "teamFilter": None, "flash": [], "motion": False}


def call_js(module, export, *args):
    """export(*args) from web/js/<module>, run by node with the arguments passed as JSON on stdin; its JSON result."""
    script = (f"import {{ {export} }} from {json.dumps((JS / module).as_uri())};\n"
              "let input = '';\n"
              "process.stdin.setEncoding('utf8');\n"
              "process.stdin.on('data', (chunk) => { input += chunk; });\n"
              f"process.stdin.on('end', () => {{ process.stdout.write(JSON.stringify({export}(...JSON.parse(input)))); }});\n")
    done = subprocess.run([NODE, "--input-type=module", "-e", script], input=json.dumps(list(args)),
                          capture_output=True, text=True, timeout=60)
    if done.returncode:
        raise AssertionError(f"node failed on {module}.{export}:\n{done.stderr}")
    return json.loads(done.stdout)


def snapshot():
    """The golden fixture as the page receives it: through JSON, as /snapshot.json serves it."""
    return json.loads(json.dumps(test_deck.render_snapshot()))


def page_text(markup):
    """Tags stripped (each to a space), entities unescaped, whitespace collapsed."""
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", markup)).split())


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


@integration_only
@needs_node
class RenderDeckTests(unittest.TestCase):
    """renderDeck over the golden fixture, cursor on Orc-Alpha, motion off."""

    @classmethod
    def setUpClass(cls):
        cls.markup = call_js("deck.js", "renderDeck", snapshot(), BASE_UI)
        cls.text = page_text(cls.markup)

    def assertShows(self, *facts):
        for fact in facts:
            with self.subTest(fact):
                self.assertIn(fact, self.text)

    def test_header_counts_and_time(self):
        self.assertShows("CODETEAM DECK", "1 UP", "2 HALTED", "1 LANES WORKING", "2 ALERTS", "15:00")

    def test_legend(self):
        self.assertShows("orc", "designer", "guard", "lane", "crew", "working", "between turns", "idle", "done",
                         "blocked")

    def test_fleet(self):
        self.assertShows("FLEET", "3 teams", "alpha", "beta", "gamma", "1/2", "down", "halted", "loop off", "7/h",
                         "300G free", "all beating")

    def test_alpha_box(self):
        self.assertShows("3 sessions", "loop 5s", "1/2 lanes", "$9.60 today", "Orc-Alpha", "Coord-a", "Coord-b",
                         "10m", "3m", "1m", "42%", "85%", "60%", "$3.20", "blocked", "typing")

    def test_beta_down_box(self):
        self.assertShows("1 session", "Kong", "$?")

    def test_halted_rows(self):
        self.assertShows("never started", "2h14m", "3 waiting")

    def test_focus_on_orc_alpha(self):
        self.assertShows("Opus 5.5", "high", "420k/1.0M", "⟲2", "$10.10", "seat today", "warm", "20m left",
                         "hit 90%", "between", "tools read", "↓4 today", "flags none")

    def test_builds(self):
        self.assertShows("BUILDS", "6 jobs", "3 running", "3 queued", "3/6", "50%", "full 1/1", "post 0/2",
                         "pre 0/2", "dev 2/∞", "f-run", "10:00", "cost 4.0", "d-run2", "pid gone", "held warm",
                         "d-q1", "wait 3m", "waits 24h", "med 2m", "max 10m", "warm held 1m wt2")

    def test_log(self):
        self.assertShows("14:59:00", "REQUEST", "Stranger", "NOTE", "↓9", "held 2", "queued 2", "bcast 1",
                         "from", "Orc-Alpha 5", "Coord-a 3", "to", "Coord-a 4")

    def test_disk(self):
        self.assertShows("DISK", "95.0G", "80.0G", "wt 40.0G", "cargo-target 12.0G", "wt2 6.0G", "target 2.0G",
                         "not measured yet", "largest 12.0G", "10m ago")

    def test_alerts_newest_first(self):
        self.assertShows("ALERTS", "newest first", "build output 12.0 GB", "Coord-a blocked for 3 min")
        self.assertLess(self.text.index("build output 12.0 GB"), self.text.index("Coord-a blocked for 3 min"))

    def test_keys(self):
        self.assertShows("move", "expand", "all agents", "team", "disk now")

    def test_no_terminal_box_or_block_characters(self):
        self.assertEqual([c for c in TERMINAL_GLYPHS if c in self.markup], [])

    def test_session_rows_carry_their_ids(self):
        for sid in ("alpha/orc", "alpha/a", "alpha/b", "beta/kong"):
            self.assertIn(f'data-id="{sid}"', self.markup)

    def test_agents_follow_the_cursor_without_all(self):
        # Orc-Alpha has no subagents, so render._agents shows no panel; Coord-a's agents stay hidden.
        self.assertNotIn("baseline tests", self.text)

    def test_all_agents_shows_coord_a_subagents(self):
        text = page_text(call_js("deck.js", "renderDeck", snapshot(), {**BASE_UI, "allAgents": True}))
        for fact in ("1 running", "2 total", "all sessions", "baseline tests", "port the parser"):
            with self.subTest(fact):
                self.assertIn(fact, text)

    def test_names_are_escaped(self):
        snap = snapshot()
        snap["teams"][0]["sessions"][0]["name"] = "<b>x</b>"
        markup = call_js("deck.js", "renderDeck", snap, BASE_UI)
        self.assertNotIn("<b>x</b>", markup)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", markup)


@integration_only
@needs_node
class HandleKeyTests(unittest.TestCase):
    def key(self, key, ui=None):
        """{ui, action, before}: handleKey's result and the ui it was given, as it stood after the call."""
        script_ui = {**BASE_UI, **(ui or {})}
        return call_js("keys.js", "handleKey", key, script_ui, snapshot()), script_ui

    def test_down_and_up_move_and_clamp(self):
        for key in ("j", "ArrowDown"):
            self.assertEqual(self.key(key)[0]["ui"]["cursor"], 1)
            self.assertEqual(self.key(key, {"cursor": 3})[0]["ui"]["cursor"], 3)
        for key in ("k", "ArrowUp"):
            self.assertEqual(self.key(key, {"cursor": 2})[0]["ui"]["cursor"], 1)
            self.assertEqual(self.key(key)[0]["ui"]["cursor"], 0)

    def test_enter_toggles_the_cursor_session(self):
        self.assertEqual(self.key("Enter", {"cursor": 1})[0]["ui"]["expanded"], ["alpha/a"])
        self.assertEqual(self.key("Enter", {"cursor": 1, "expanded": ["alpha/a"]})[0]["ui"]["expanded"], [])

    def test_a_toggles_all_agents(self):
        self.assertIs(self.key("a")[0]["ui"]["allAgents"], True)
        self.assertIs(self.key("a", {"allAgents": True})[0]["ui"]["allAgents"], False)

    def test_t_cycles_teams_and_resets_the_cursor(self):
        for before, after in ((None, "alpha"), ("alpha", "beta"), ("beta", "gamma"), ("gamma", None)):
            result = self.key("t", {"teamFilter": before, "cursor": 2 if before is None else 0})[0]
            self.assertEqual(result["ui"]["teamFilter"], after)
            self.assertEqual(result["ui"]["cursor"], 0)

    def test_d_asks_for_disk_now(self):
        self.assertEqual(self.key("d")[0]["action"], "disk-now")

    def test_other_keys_have_no_action(self):
        for key in ("x", "q", "Escape"):
            result = self.key(key, {"cursor": 1})[0]
            self.assertIsNone(result["action"])
            self.assertEqual(result["ui"]["cursor"], 1)

    def test_input_is_not_mutated(self):
        script = (f"import {{ handleKey }} from {json.dumps((JS / 'keys.js').as_uri())};\n"
                  f"const snap = {json.dumps(snapshot())};\n"
                  f"const ui = {json.dumps(BASE_UI)};\n"
                  "const before = JSON.stringify(ui);\n"
                  "for (const key of ['j', 'k', 'Enter', 'a', 't', 'd']) handleKey(key, ui, snap);\n"
                  "process.stdout.write(JSON.stringify(JSON.stringify(ui) === before));\n")
        done = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True,
                              timeout=60)
        self.assertEqual(done.stdout, "true", done.stderr)


@integration_only
@needs_node
class VisibleTests(unittest.TestCase):
    def ids(self, team_filter):
        return [row["id"] for row in call_js("visible.js", "visible", snapshot(), team_filter)]

    def test_all_teams_match_render_visible(self):
        from codeteam2.deck import render
        expected = [sid for sid, _, _ in render.visible(snapshot(), None)]
        self.assertEqual(expected, ["alpha/orc", "alpha/a", "alpha/b", "beta/kong"])
        self.assertEqual(self.ids(None), expected)

    def test_team_filter_matches_render_visible(self):
        from codeteam2.deck import render
        expected = [sid for sid, _, _ in render.visible(snapshot(), "beta")]
        self.assertEqual(expected, ["beta/kong"])
        self.assertEqual(self.ids("beta"), expected)


class FakeCollector:
    def latest(self, now=None):
        return test_deck.render_snapshot(), []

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
