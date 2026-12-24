from pathlib import Path

import pytest

from dan.paths.queue import queue_path
from dan.paths.queue_conf_path import queue_conf_path


@pytest.mark.parametrize("env, fallback, expected", [
    pytest.param({"CODETEAM_QUEUE_CONF": "/etc/q.toml"}, "~/run/queue.toml", "/etc/q.toml", id="absolute"),
    pytest.param({"CODETEAM_QUEUE_CONF": "~/c.toml"}, "~/run/queue.toml", "/home/u/c.toml", id="tilde"),
    pytest.param({"CODETEAM_QUEUE_CONF": "conf/q.toml"}, "~/run/queue.toml", "/work/conf/q.toml", id="relative"),
    pytest.param({"CCDAN_QUEUE_CONF": "/old/q.toml"}, "~/run/queue.toml", "/home/u/run/queue.toml", id="ccdan-key-ignored"),
    pytest.param({}, "~/run/queue.toml", "/home/u/run/queue.toml", id="missing-expanded"),
    pytest.param({}, Path("run/queue.toml"), "/work/run/queue.toml", id="missing-joined"),
    pytest.param({"CODETEAM_QUEUE_CONF": ""}, "~/run/queue.toml", "/home/u/run/queue.toml", id="blank"),
])
def test_queue_conf_path(env, fallback, expected):
    expand = lambda p: "/home/u" + str(p)[1:] if str(p).startswith("~") else str(p)
    assert queue_conf_path(env, Path("/work"), fallback, expand) == Path(expected)


@pytest.mark.parametrize("env, expected", [
    pytest.param({"CODETEAM_QUEUE_DIR": "~/queues"}, "/home/u/queues", id="override"),
    pytest.param({"CCDAN_QUEUE_DIR": "/old/queues"}, "/checkout/run/queue", id="ccdan-key-ignored"),
])
def test_queue_path(env, expected):
    expand = lambda p: "/home/u" + p[1:] if p.startswith("~") else p
    assert queue_path(env, expand, lambda: Path("/checkout")) == Path(expected)
