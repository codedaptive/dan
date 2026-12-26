# codechi:test zut
from pathlib import Path

from dan.deck.server.log_error import log_error
from dan.paths.env_name import env_name
from dan.testing.deck import fake_deck


def test_log_error():
    ports = fake_deck(environ={env_name("CODETEAM_DECK_LOG"): "~nosuchuser/deck.log"})
    log_error(ports, "boom")
    assert ports.files.read_text(Path("~nosuchuser/deck.log")).endswith(" boom\n")
