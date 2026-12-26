# codechi:test zut
from pathlib import Path

import pytest

from dan.deck.collect.queue_dirs import queue_dirs
from dan.paths.env_name import env_name
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


@pytest.mark.parametrize("source,value,expected", [
    pytest.param("given", "~nosuchuser", lambda: [("~nosuchuser", Path("~nosuchuser/run/queue"))],
                 id="unknown-user-given"),
    pytest.param("environment", "~nosuchuser", lambda: [("~nosuchuser", Path("~nosuchuser/run/queue"))],
                 id="unknown-user-environment"),
    pytest.param("manifest", "~nosuchuser", lambda: [("home", loop.files.home / "run/queue"),
                 ("~nosuchuser", Path("~nosuchuser/run/queue"))], id="unknown-user-manifest-repo"),
    pytest.param("given", "~bad\0user", lambda: [], id="nul-user-given"),
    pytest.param("environment", "~bad\0user", lambda: [], id="nul-user-environment"),
    pytest.param("manifest", "~bad\0user", lambda: [("home", loop.files.home / "run/queue")],
                 id="nul-user-manifest-repo"),
])
def test_queue_dirs(source, value, expected):
    queue = f"{value}/run/queue"
    environ = {env_name("CODETEAM_QUEUE_DIR"): queue} if source == "environment" else {}
    ports = fake_deck(environ=environ)
    manifest = loop.root / "team.toml"
    manifest_value = value.replace("\0", "\\u0000")
    ports.files.write_text(manifest, f'repo = "{manifest_value}"\n')
    given = [queue] if source == "given" else None
    assert queue_dirs(ports, given, [manifest], home=loop.files.home) == expected()
