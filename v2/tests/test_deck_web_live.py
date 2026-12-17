# codechi:test rit
"""Deck web program reports its actual port or an actionable bind failure."""
import errno
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from codeteam2 import deck_serve
from dan.testing.deck import fake_deck


@pytest.mark.program
@pytest.mark.parametrize("failure", [None, errno.EADDRINUSE, errno.EACCES])
def test_serve_port(monkeypatch, tmp_path, failure):
    server = Mock(server_address=("127.0.0.1", 43120))
    server.serve_forever.side_effect = KeyboardInterrupt
    bind = Mock(return_value=server, side_effect=OSError(failure, "busy") if failure else None)
    thread = Mock()
    monkeypatch.setattr(deck_serve, "deck_ports", fake_deck)
    monkeypatch.setattr(deck_serve, "build_server", bind)
    monkeypatch.setattr(deck_serve, "threading", SimpleNamespace(Thread=thread))
    lines = []
    port = 8770 if failure else 0
    result = deck_serve.serve([], port=port, interval=2.0, thresholds=None, motion_on=False,
                              out=lines.append, web_dir=tmp_path)
    assert bind.call_args.kwargs["port"] == port
    if failure:
        assert result == 1
        assert lines == ["codeteam2 deck: port 8770 is busy; choose another with --port"]
        thread.assert_not_called()
    else:
        assert result == 0
        assert lines == ["http://127.0.0.1:43120/"]
        server.server_close.assert_called_once_with()
