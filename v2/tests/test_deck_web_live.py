"""HTTP integration tests against a loopback server and a fake collector."""
import http.client
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from conftest import integration_only

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class FakeCollector:
    def __init__(self):
        self.scans = 0

    def latest(self):
        return {"teams": [{"name": "alpha"}]}, [{"text": "warning"}]

    def disk_now(self):
        self.scans += 1


@integration_only
class LiveServerTests(unittest.TestCase):
    def setUp(self):
        from codeteam2.deck.server.build_server import build_server

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "index.html").write_text('<html data-motion="{{motion}}" data-interval="{{interval}}"></html>')
        (root / "deck.css").write_text("body { color: red; }")
        env = patch.dict(os.environ, {"CODETEAM_DECK_LOG": str(root / "deck.log")})
        env.start()
        self.addCleanup(env.stop)
        self.collector = FakeCollector()
        self.server = build_server(self.collector, port=0, web_dir=root, motion_on=True, interval=2.0)
        self.addCleanup(self.server.server_close)
        self.port = self.server.server_address[1]
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, headers=headers or {})
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def test_binds_only_loopback(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_requests(self):
        csp = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
               "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        same_origin = {"Origin": f"http://127.0.0.1:{self.port}"}
        # (case, method, path, headers, what the answer shows, disk scans the request started). An answer shows
        # status, content_type (its start), headers (exact values), body (exact), body_has (substrings) or json.
        rows = [
            ("the page", "GET", "/", {},
             {"status": 200, "content_type": "text/html", "body_has": (b'data-motion="on"', b'data-interval="2.0"'),
              "headers": {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                          "Content-Security-Policy": csp}}, 0),
            ("the snapshot with the alert log", "GET", "/snapshot.json", {},
             {"status": 200, "content_type": "application/json",
              "json": {"teams": [{"name": "alpha"}], "alert_log": [{"text": "warning"}]}}, 0),
            ("an untrusted host", "GET", "/", {"Host": f"evil.example:{self.port}"}, {"status": 403}, 0),
            ("disk-now without an origin", "POST", "/disk-now", {}, {"status": 403}, 0),
            ("disk-now from another origin", "POST", "/disk-now", {"Origin": "http://evil.example"}, {"status": 403},
             0),
            ("disk-now from the page's origin", "POST", "/disk-now", same_origin, {"status": 204, "body": b""}, 1),
            ("a stylesheet", "GET", "/deck.css", {},
             {"status": 200, "content_type": "text/css", "body": b"body { color: red; }"}, 0),
        ]
        for case, method, path, headers, shows, scans in rows:
            with self.subTest(case):
                self.collector.scans = 0
                status, got_headers, body = self.request(method, path, headers)
                self.assertEqual(status, shows["status"])
                if "content_type" in shows:
                    self.assertTrue(got_headers["Content-Type"].startswith(shows["content_type"]))
                for name, value in shows.get("headers", {}).items():
                    self.assertEqual(got_headers[name], value)
                if "body" in shows:
                    self.assertEqual(body, shows["body"])
                for part in shows.get("body_has", ()):
                    self.assertIn(part, body)
                if "json" in shows:
                    self.assertEqual(json.loads(body), shows["json"])
                self.assertEqual(self.collector.scans, scans)


@integration_only
class LiveFileLookupTests(unittest.TestCase):
    def setUp(self):
        from codeteam2.deck.server.build_server import build_server

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.web = root / "web"
        self.web.mkdir()
        (self.web / "js").mkdir()
        (self.web / "index.html").write_text("<html></html>")
        (self.web / "notes.txt").write_text("private notes")
        (root / "outside.js").write_bytes(b"outside();")
        (self.web / "js" / "link.js").symlink_to(root / "outside.js")
        env = patch.dict(os.environ, {"CODETEAM_DECK_LOG": str(root / "deck.log")})
        env.start()
        self.addCleanup(env.stop)
        self.server = build_server(FakeCollector(), port=0, web_dir=self.web, motion_on=False, interval=2.0)
        self.addCleanup(self.server.server_close)
        self.port = self.server.server_address[1]
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, path):
        try:
            return LiveServerTests.request(self, "GET", path)
        except http.client.RemoteDisconnected:
            return None, {}, b""

    def test_paths_outside_the_served_files_are_not_found(self):
        for path in ("/js/link.js", "/notes.txt", "/../outside.js"):
            with self.subTest(path):
                self.assertEqual(self.request(path)[0], 404)


@integration_only
class PortZeroTests(unittest.TestCase):
    def test_port_zero_prints_the_port_the_server_bound(self):
        # codeteam-jj S-12: --port 0 printed http://127.0.0.1:0/ while the server listened on a free port (D441)
        from http.server import ThreadingHTTPServer

        from codeteam2.deck.server import serve as serve_module

        class StillCollector:
            def __init__(self, *args):
                pass

            def run(self):
                pass

            def stop(self):
                pass

        bound = []

        def serve_once(server, *args, **kwargs):
            bound.append(server.server_address[1])
            raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as tmp, patch.object(serve_module, "Collector", StillCollector), \
                patch.object(ThreadingHTTPServer, "serve_forever", serve_once):
            lines = []
            result = serve_module.serve([], port=0, interval=2.0, thresholds=None, motion_on=False,
                                        out=lines.append, web_dir=Path(tmp))
        self.assertEqual(result, 0)
        self.assertNotEqual(bound, [0])
        self.assertEqual(lines, [f"http://127.0.0.1:{bound[0]}/"])


@integration_only
class BusyPortTests(unittest.TestCase):
    def test_busy_port_returns_one_line_naming_port_option(self):
        from codeteam2.deck.server.serve import serve

        # The port held on the loopback address the deck binds, and on every address.
        for address in ("127.0.0.1", "0.0.0.0"):
            with self.subTest(address), tempfile.TemporaryDirectory() as tmp, socket.socket() as held:
                held.bind((address, 0))
                held.listen()
                port = held.getsockname()[1]
                lines = []
                with patch.dict(os.environ, {"CODETEAM_DECK_LOG": str(Path(tmp) / "deck.log")}):
                    result = serve([], port=port, interval=2.0, thresholds=None, motion_on=False,
                                   out=lines.append, web_dir=Path(tmp))
                self.assertEqual(result, 1)
                # One line, naming the busy port and the option that picks another.
                self.assertEqual(len(lines), 1, lines)
                self.assertRegex(lines[0], rf"(?<!\d){port}(?!\d)")
                self.assertIn("--port", lines[0].split())
