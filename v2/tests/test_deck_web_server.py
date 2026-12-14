"""Unit tests for the deck web server; all collector dependencies are fakes."""
from conftest import deck_inputs
from dan.testing.deck import fake_deck
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch


class RouteTests(unittest.TestCase):
    def test_route_table(self):
        from dan.deck.server.route import route

        host = {"Host": "localhost:8770"}
        cases = [
            ("GET", "/", {}, (403, "refuse", None)),
            ("GET", "/missing", {"Host": "evil.example:8770"}, (403, "refuse", None)),
            ("GET", "/?q=1#part", host, (200, "page", "index.html")),
            ("POST", "/", host, (405, "refuse", None)),
            ("GET", "/snapshot.json?x=1", host, (200, "snapshot", None)),
            ("POST", "/snapshot.json", host, (405, "refuse", None)),
            ("GET", "/js/main.js#part", host, (200, "static", "js/main.js")),
            ("PUT", "/deck.css", host, (405, "refuse", None)),
            ("GET", "/index.html", host, (404, "refuse", None)),
            ("GET", "/../secret", host, (404, "refuse", None)),
            ("GET", "/missing", host, (404, "refuse", None)),
        ] + [("GET", "/", {"Host": value}, expected) for value, expected in (
            ("127.0.0.1:8770", (200, "page", "index.html")),
            ("localhost:8770", (200, "page", "index.html")),
            ("LOCALHOST:8770", (200, "page", "index.html")),
            *((value, (403, "refuse", None)) for value in
              (None, "localhost", "localhost:9000", "evil.example:8770", "localhost:8770.evil")),
        )]
        for method, path, headers, expected in cases:
            with self.subTest(method=method, path=path, headers=headers):
                self.assertEqual(route(method, path, headers, 8770,
                                       {"index.html", "deck.css", "js/main.js"}), expected)


class PayloadTests(unittest.TestCase):
    def test_web_files_only_regular_allowed_suffixes(self):
        from dan.deck.server.web_files import web_files

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "js").mkdir()
            for name in ("index.html", "deck.css", "js/main.js", "secret.json", "notes.txt"):
                (root / name).write_text("fixture")
            (root / "folder.css").mkdir()
            self.assertEqual(web_files(deck_inputs().files, root), {"index.html": root / "index.html",
                                               "deck.css": root / "deck.css",
                                               "js/main.js": root / "js/main.js"})

    def test_page_html_replaces_motion_and_interval(self):
        from dan.deck.server.page_html import page_html

        template = '<html data-motion="{{motion}}" data-interval="{{interval}}">{{motion}}</html>'
        self.assertEqual(page_html(template, True, 2.0),
                         '<html data-motion="on" data-interval="2.0">on</html>')
        self.assertEqual(page_html(template, False, 0.5),
                         '<html data-motion="off" data-interval="0.5">off</html>')

    def test_snapshot_payload_preserves_json_fixture_and_adds_alert_log(self):
        from dan.deck.server.snapshot_payload import snapshot_payload

        fixture = json.loads((Path(__file__).parent / "deck_snapshot_golden.json").read_text())
        payload = json.loads(snapshot_payload(fixture, [{"text": "alert é"}]).decode("utf-8"))
        self.assertEqual(payload.pop("alert_log"), [{"text": "alert é"}])
        self.assertEqual(payload, fixture)


class HandlerFileLookupTests(unittest.TestCase):
    def setUp(self):
        from codeteam2.deck_handler import make_handler

        self.files = self.listed()
        self.listing = patch("codeteam2.deck_handler.web_files", side_effect=lambda files, root: dict(self.files))
        self.web_files = self.listing.start()
        self.addCleanup(self.listing.stop)
        files = deck_inputs().files
        for method in ("read_text", "read_bytes"):
            reader = patch.object(files, method, side_effect=lambda path, m=method: getattr(path, m)())
            reader.start()
            self.addCleanup(reader.stop)
        cls = make_handler(Mock(), Path("/fake/web"), False, 2.0)
        self.handler = cls.__new__(cls)
        self.handler.command = "GET"
        self.handler.headers = {"Host": "localhost:8770"}
        self.handler.server = SimpleNamespace(server_address=("127.0.0.1", 8770))
        self.handler._send = Mock()

    @staticmethod
    def listed():
        """The web folder's listing: a page, a script, and a script deleted after it was listed."""
        return {
            "index.html": Mock(suffix=".html", read_text=Mock(return_value="<html></html>")),
            "js/existing.js": Mock(suffix=".js", read_bytes=Mock(return_value=b"existing();")),
            "js/gone.js": Mock(suffix=".js", read_bytes=Mock(side_effect=FileNotFoundError(2, "gone"))),
        }

    def request(self, path):
        self.handler.path = path
        self.handler._send.reset_mock()
        try:
            self.handler._dispatch()
        except (KeyError, FileNotFoundError):
            return None
        return self.handler._send.call_args.args if self.handler._send.called else None

    def test_lookup(self):
        js = "text/javascript; charset=utf-8"

        def add_late(files):
            files["js/late.js"] = Mock(suffix=".js", read_bytes=Mock(return_value=b"late();"))

        def drop_existing(files):
            del files["js/existing.js"]

        def drop_index(files):
            del files["index.html"]

        def page_vanishes(files):
            files["index.html"].read_text.side_effect = FileNotFoundError(2, "gone")

        # (case, steps of (change to the web folder's listing or None, path, the _send arguments or only the
        # status)): the folder is listed on each request, and a file gone when read is not found.
        rows = [
            ("a name added after start", [(add_late, "/js/late.js", (200, js, b"late();"))]),
            ("a served name dropped", [(None, "/js/existing.js", (200, js, b"existing();")),
                                       (drop_existing, "/js/existing.js", 404)]),
            ("no index", [(drop_index, "/", 404)]),
            ("a static file removed between listing and read", [(None, "/js/gone.js", 404)]),
            ("the page removed between listing and read", [(page_vanishes, "/", 404)]),
        ]
        for case, steps in rows:
            with self.subTest(case):
                self.files = self.listed()
                for change, path, expected in steps:
                    if change:
                        change(self.files)
                    result = self.request(path)
                    self.assertIsNotNone(result)
                    self.assertEqual(result if isinstance(expected, tuple) else result[0], expected)

    def test_listing_is_read_once_per_request_from_web_folder(self):
        self.web_files.reset_mock()
        self.request("/js/existing.js")
        self.request("/js/existing.js")
        self.assertEqual(self.web_files.call_args_list, [call(deck_inputs().files, Path("/fake/web")), call(deck_inputs().files, Path("/fake/web"))])


class FakeCollect:
    class Cache:
        pass

    def __init__(self):
        self.calls = 0
        self.fail = False
        self.at = 100.0

    def collect(self, ports, names, *, cache, thresholds):
        self.calls += 1
        if self.fail:
            raise ValueError("fake collect failed")
        return {"at": self.at, "teams": [{"name": "alpha", "root": "/fake/root", "home": "/fake/home"}],
                "alerts": []}


class CollectorTests(unittest.TestCase):
    def setUp(self):
        from dan.deck.server.collector import Collector

        from dan.testing import scheduler
        self.log = scheduler.root / "deck.log"
        self.inputs = fake_deck(environ={"CODETEAM_DECK_LOG": str(self.log)})
        self.now = 100.0
        scheduler.clock.wall_ns = int(self.now * 1e9)
        self.collect_mod = FakeCollect()
        self.collector = Collector(self.inputs, ["alpha"], 2.0, None, collect_mod=self.collect_mod)

    def test_first_tick_collects(self):
        self.assertTrue(self.collector.tick(100.0))
        self.assertEqual(self.collect_mod.calls, 1)
        self.assertEqual(self.collector.latest(100.0)[0]["teams"][0]["name"], "alpha")

    def test_latest_while_active_never_collects(self):
        self.assertEqual(self.collector.latest(100.0), ({}, []))
        self.assertEqual(self.collect_mod.calls, 0)
        self.collector.latest(101.0)
        self.assertEqual(self.collect_mod.calls, 0)

    def test_latest_after_idle_returns_fresh_snapshot(self):
        from dan.deck.server.collector import Collector

        for case, idle_tick in (("idle seen by a tick", True), ("idle by the clock, no tick since", False)):
            with self.subTest(case=case):
                collect_mod = FakeCollect()
                collector = Collector(self.inputs, ["alpha"], 2.0, None, collect_mod=collect_mod)
                self.assertTrue(collector.tick(100.0))
                if idle_tick:
                    self.assertFalse(collector.tick(130.0))
                collect_mod.at = 131.0
                self.assertEqual(collector.latest(131.0)[0]["at"], 131.0)
                self.assertEqual(collect_mod.calls, 2)

    def test_latest_returns_previous_pair_when_collect_lock_is_held(self):
        self.collector.tick(100.0)
        previous = self.collector.latest(100.0)
        self.collector._collect_lock.acquire()
        self.addCleanup(self.collector._collect_lock.release)
        self.assertIs(self.collector.latest(131.0, timeout=0), previous)
        self.assertEqual(self.collect_mod.calls, 1)

    def test_request_stamped_before_idle_but_arriving_after_idle_tick_wakes_collector(self):
        self.collector.tick(100.0)
        self.assertFalse(self.collector.tick(130.0))
        self.collector.latest(129.9)
        self.assertTrue(self.collector._wake.is_set())

    def test_failed_collect_keeps_previous_pair_and_logs(self):
        self.collector.tick(100.0)
        previous = self.collector.latest(100.0)
        self.collect_mod.fail = True
        self.collector.tick(101.0)
        self.assertEqual(self.collector.latest(101.0), previous)
        self.assertIn("fake collect failed", self.inputs.files.read_text(self.log))

    def test_run_logs_tick_exception(self):
        from dan.deck.server import collector as app

        def bad_refresh(*args):
            self.collector.stop()
            raise RuntimeError("fake tick failed")

        with patch.object(app, "_refresh", side_effect=bad_refresh):
            self.collector.run()
        self.assertIn("fake tick failed", self.inputs.files.read_text(self.log))
