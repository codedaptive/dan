# codechi:test zut
from pathlib import Path

import pytest

from dan.deck.collect.queue_dirs import queue_dirs
from dan.paths.env_name import env_name
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


@pytest.mark.parametrize("source", [
    pytest.param("given", id="unknown-user-given"),
    pytest.param("environment", id="unknown-user-environment"),
    pytest.param("manifest", id="unknown-user-manifest-repo"),
])
def test_queue_dirs(source):
    environ = {env_name("CODETEAM_QUEUE_DIR"): "~nosuchuser/run/queue"} if source == "environment" else {}
    ports = fake_deck(environ=environ)
    manifest = loop.root / "team.toml"
    ports.files.write_text(manifest, 'repo = "~nosuchuser"\n')
    given = ["~nosuchuser/run/queue"] if source == "given" else None
    expected = [("~nosuchuser", Path("~nosuchuser/run/queue"))]
    if source == "manifest":
        expected.insert(0, ("home", loop.files.home / "run/queue"))
    assert queue_dirs(ports, given, [manifest], home=loop.files.home) == expected
