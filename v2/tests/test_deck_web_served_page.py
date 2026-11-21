"""The real web folder served by build_server on 127.0.0.1: the page, every asset and import it links, and no
external URL. Every case needs a socket and node, so the class is integration (rule 11) and skips without node."""
import http.client
import os
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from conftest import integration_only

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import WEB, needs_node, render_snapshot  # noqa: E402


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
