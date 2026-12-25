# codechi:test zit
"""The queue command lists the held squashes."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue.display import cmd_queue


@pytest.mark.parametrize("held,expected", [
    pytest.param([], "queue empty\n", id="empty"),
    pytest.param(["c1  app  HELD  waits: held by Orc 11-21 12:18: quiet", "c2  web  HELD  waits: held by Orc 11-21 12:19: order"],
                 "c1  app  HELD  waits: held by Orc 11-21 12:18: quiet\n"
                 "c2  web  HELD  waits: held by Orc 11-21 12:19: order\n", id="held"),
])
def test_cmd_queue(capsys, held, expected):
    cmd_queue(object(), SimpleNamespace(), ports=SimpleNamespace(held_squash_rows=Mock(return_value=held)))
    assert capsys.readouterr().out == expected
