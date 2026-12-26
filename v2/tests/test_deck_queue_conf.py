# codechi:test zut
from pathlib import Path

import pytest

from dan.deck.collect.first_queue_conf import first_queue_conf
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


@pytest.mark.parametrize(
    "environ,override,expected",
    [
        pytest.param({"CODETEAM_QUEUE_CONF": "conf/queue.toml"}, None,
                     lambda: loop.root / "cwd" / "conf/queue.toml", id="relative-env"),
        pytest.param({"CODETEAM_QUEUE_CONF": "/etc/q/queue.toml"}, None,
                     lambda: Path("/etc/q/queue.toml"), id="absolute-env"),
        pytest.param({"CODETEAM_QUEUE_CONF": "~/q.toml"}, None,
                     lambda: loop.files.home / "q.toml", id="home-env"),
        pytest.param({"CODETEAM_QUEUE_CONF": "/etc/q/queue.toml"}, "~/o.toml",
                     lambda: loop.files.home / "o.toml", id="override-before-env"),
        pytest.param({}, None, lambda: Path("/srv/team/run/queue.toml"), id="folder-fallback"),
        pytest.param({"CODETEAM_QUEUE_CONF": "~nosuchuser/q.toml"}, None,
                     lambda: loop.root / "cwd" / "~nosuchuser/q.toml", id="unknown-user-env"),
        pytest.param({"CODETEAM_QUEUE_CONF": "/etc/q/queue.toml"}, "~nosuchuser/o.toml",
                     lambda: loop.root / "cwd" / "~nosuchuser/o.toml", id="unknown-user-override"),
        pytest.param({}, "o/queue.toml",
                     lambda: loop.root / "cwd" / "o/queue.toml", id="relative-override"),
    ],
)
def test_first_queue_conf(environ, override, expected):
    ports = fake_deck(environ=environ)
    assert first_queue_conf(ports, override, Path("/srv/team/run/queue")) == expected()
