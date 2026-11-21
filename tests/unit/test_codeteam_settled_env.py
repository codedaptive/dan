import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_settled_env import settled_env  # noqa: E402


@pytest.mark.parametrize("job, expected, copied", [
    ({"state": "done", "ticket": "T1", "env": {"JOBENV_FAKE": "x"}, "result": "example"},
     {"state": "done", "ticket": "T1", "env": {}, "result": "example"}, True),
    ({"state": "broken", "ticket": "T1", "env": {"JOBENV_FAKE": "x"}, "result": "example"},
     {"state": "broken", "ticket": "T1", "env": {}, "result": "example"}, True),
    ({"state": "queued", "env": {"JOBENV_FAKE": "x"}, "ticket": "T1"},
     {"state": "queued", "env": {"JOBENV_FAKE": "x"}, "ticket": "T1"}, False),
    ({"state": "running", "env": {"JOBENV_FAKE": "x"}, "ticket": "T1"},
     {"state": "running", "env": {"JOBENV_FAKE": "x"}, "ticket": "T1"}, False),
    ({"state": "done", "ticket": "T1"}, {"state": "done", "ticket": "T1"}, False),
    ({"state": "broken", "ticket": "T1"}, {"state": "broken", "ticket": "T1"}, False),
    ({"state": "done", "env": {}}, {"state": "done", "env": {}}, True),
], ids=["done", "broken", "queued", "running", "done-no-env", "broken-no-env", "empty-env"])
def test_settled_env(job, expected, copied):
    original = deepcopy(job)
    result = settled_env(job)
    assert result == expected
    if copied:
        assert result is not job
    assert job == original
