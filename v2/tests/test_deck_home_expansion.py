# codechi:test zit
"""queue_dirs reads a leading ~ in a given or $CODETEAM_QUEUE_DIR folder as the user's home: HOME is a tmp folder
here, so Path.home() is that folder. The per-site rows that read real files are integration/test_deck_home_neutral."""
from loop_support import deck_inputs
import os

import pytest

from deck_support import home  # noqa: F401  (pytest fixture)


@pytest.mark.parametrize(("queue_dir", "env", "want"), [
    ("~/a/run/queue", None, [("a", "a/run/queue")]),
    (["~/a/run/queue", "~/b/run/queue"], None, [("a", "a/run/queue"), ("b", "b/run/queue")]),
    (None, os.pathsep.join(["~/a/run/queue", "~/b/run/queue"]), [("a", "a/run/queue"), ("b", "b/run/queue")]),
], ids=["explicit-str", "explicit-list", "environment"])
def test_queue_dirs_expands_tilde(home, monkeypatch, queue_dir, env, want):  # noqa: F811
    from dan.deck.collect.queue_dirs import queue_dirs

    if env:
        monkeypatch.setenv("CODETEAM_QUEUE_DIR", env)
    assert queue_dirs(deck_inputs(), queue_dir, []) == [(label, home / rel) for label, rel in want]
