# codechi:test zut
from pathlib import Path

import pytest

from dan.deck.collect.queue_dirs import queue_dirs
from dan.fakes.files import FakeFiles
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


@pytest.mark.parametrize(("looping", "manifests", "expected"), [
    pytest.param(
        Path("/bad/run/queue"), [Path("/manifests/bad.toml"), Path("/manifests/good.toml")],
        [("home-checkout", Path("/home-checkout/run/queue")), ("good", Path("/good/run/queue"))],
        id="manifest-queue-loops",
    ),
    pytest.param(
        Path("/home-checkout/run/queue"), [Path("/manifests/good.toml")],
        [("good", Path("/good/run/queue"))],
        id="home-queue-loops",
    ),
    pytest.param(
        None, [Path("/manifests/deep.toml"), Path("/manifests/good.toml")],
        [("home-checkout", Path("/home-checkout/run/queue")), ("good", Path("/good/run/queue"))],
        id="manifest-too-deep",
    ),
])
def test_queue_dirs_skips_looping_folders(looping, manifests, expected):
    files = FakeFiles("/manifests", "/home-checkout/run", "/bad/run", "/good/run", clock=loop.clock)
    files.write_text(Path("/manifests/bad.toml"), 'repo = "/bad"\n')
    files.write_text(Path("/manifests/good.toml"), 'repo = "/good"\n')
    files.write_text(Path("/manifests/deep.toml"), "x=" + "[" * 5000 + "]" * 5000)
    if looping is not None:
        files.symlink(looping, looping)
    ports = fake_deck(files=files, environ={})

    assert queue_dirs(ports, None, manifests, home=Path("/home-checkout")) == expected
