# codechi:test rit
"""Every asset linked from the shipped page resolves through the deck route table."""
import re
import unittest

import pytest

from dan.deck.server.page_html import page_html
from dan.deck.server.route import route
from dan.deck.server.web_files import web_files
from deck_support import WEB


class ServedPageTests(unittest.TestCase):
    @pytest.fixture(autouse=True)
    def assets(self, shared_files, tmp_path):
        self.files = shared_files
        for source in WEB.rglob("*"):
            if source.is_file() and not source.is_symlink():
                path = tmp_path / source.relative_to(WEB)
                shared_files.ensure_folder(path.parent)
                shared_files.write(path, source.read_bytes())
        self.names = web_files(shared_files, tmp_path)

    def get(self, path):
        status, kind, name = route("GET", path, {"Host": "localhost:8770"}, 8770, self.names)
        if status != 200:
            return status, ""
        text = self.files.read_text(self.names[name])
        return status, page_html(text, False, 2.0) if kind == "page" else text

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
