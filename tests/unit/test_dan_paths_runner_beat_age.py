from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.paths.runner_beat_age import runner_beat_age


class Files:
    def __init__(self, entries):
        self.entries = entries

    def read_text(self, path):
        if path not in self.entries:
            raise FileNotFoundError(path)
        return self.entries[path]


class Clock:
    def now(self):
        return 1000.0


@pytest.mark.parametrize("entries, expected", [
    pytest.param({Path("/queue/queue-runner.json"): '{"beat": 990.5}'}, 9.5, id="numeric"),
    pytest.param({}, None, id="missing-file"),
    pytest.param({Path("/queue/queue-runner.json"): "{"}, None, id="bad-json"),
    pytest.param({Path("/queue/queue-runner.json"): "[]"}, None, id="non-dict"),
    pytest.param({Path("/queue/queue-runner.json"): "{}"}, None, id="no-key"),
    pytest.param({Path("/queue/queue-runner.json"): '{"beat": "990.5"}'}, None, id="string"),
    pytest.param({Path("/queue/queue-runner.json"): '{"beat": true}'}, None, id="bool"),
    pytest.param({Path("/queue/queue-runner.json"): '{"beat": NaN}'}, None, id="nan"),
    pytest.param({Path("/queue/queue-runner.json"): '{"beat": Infinity}'}, None, id="infinity"),
])
def test_runner_beat_age(entries, expected):
    ports = SimpleNamespace(files=Files(entries), clock=Clock())
    result = runner_beat_age(Path("/queue/q"), ports=ports)
    assert result == expected
    assert type(result) is type(expected)
