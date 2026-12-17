# codechi:test rit
"""Byte and route fixtures captured from the pre-W3d tree 3da5dff37, without binding a socket."""
import json
from pathlib import Path

from dan.deck.server.page_html import page_html
from dan.deck.server.route import route
from dan.deck.server.snapshot_payload import snapshot_payload
from dan.deck.server.web_files import web_files

from loop_support import deck_inputs

TESTS = Path(__file__).parent
WEB = TESTS.parents[1] / "lib/dan/deck/web"


def test_http_contract():
    files = web_files(deck_inputs().files, WEB)
    decisions = json.loads((TESTS / "deck_routes_golden.json").read_bytes())
    assert set(files) == {path[1:] for _, path, _, _ in decisions if path.endswith((".css", ".js", ".html"))
                          and ".." not in path}
    for method, path, host, expected in decisions:
        assert list(route(method, path, {"Host": host}, 8770, files)) == expected
    page = page_html(files["index.html"].read_text(), False, 2.0)
    assert page.encode() == (TESTS / "deck_page_golden.html").read_bytes()
    fixture = json.loads((TESTS / "deck_snapshot_golden.json").read_bytes())
    payload = snapshot_payload(fixture, [{"at": 42, "text": "α · idle"}])
    assert payload == (TESTS / "deck_payload_golden.json").read_bytes()
