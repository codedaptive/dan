# codechi:test zut
from pathlib import Path

import pytest

from dan.paths.metrics_dir import metrics_dir


@pytest.mark.parametrize(
    ("environ", "home", "kwargs", "expected"),
    [
        ({"CLAUDE_METRICS_DIR": "/var/metrics"}, Path("/home/u"), {}, Path("/var/metrics")),
        ({"CLAUDE_METRICS_DIR": "~/metrics"}, "/home/u", {}, Path("/home/u/metrics")),
        ({"CLAUDE_METRICS_DIR": ""}, Path("/home/u"), {}, Path("/home/u/.local/state/ccdan/statusline")),
        ({}, Path("/home/u"), {}, Path("/home/u/.local/state/ccdan/statusline")),
        ({"CLAUDE_METRICS_DIR": "~bob/x"}, "/home/u", {"named_user": {"bob": "/Users/bob"}.get}, Path("/Users/bob/x")),
        ({"CLAUDE_METRICS_DIR": "~bob/x"}, "/home/u", {}, Path("~bob/x")),
    ],
    ids=["override", "tilde", "empty", "default", "named_user", "unknown_user"],
)
def test_metrics_dir(environ, home, kwargs, expected):
    result = metrics_dir(environ, home, **kwargs)
    assert result == expected
    assert isinstance(result, Path)
