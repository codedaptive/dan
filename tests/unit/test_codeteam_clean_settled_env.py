# codechi:test zut
import pytest

from dan.buildq.settlement import clean_settled_env


@pytest.mark.parametrize("jobs, rejected, count, calls", [
    ([{"ticket": "D", "state": "done", "env": {"JOBENV_FAKE": "x"}},
      {"ticket": "B", "state": "broken", "env": {"JOBENV_FAKE": "x"}},
      {"ticket": "Q", "state": "queued", "env": {"JOBENV_FAKE": "x"}},
      {"ticket": "R", "state": "running", "env": {"JOBENV_FAKE": "x"}},
      {"ticket": "E", "state": "done", "env": {}},
      {"ticket": "N", "state": "broken"}], (), 2, [("D", {"env": {}}, "done"), ("B", {"env": {}}, "broken")]),
    ([{"ticket": "D", "state": "done", "env": {"JOBENV_FAKE": "x"}},
      {"ticket": "B", "state": "broken", "env": {"JOBENV_FAKE": "x"}}], ("D",), 1,
     [("D", {"env": {}}, "done"), ("B", {"env": {}}, "broken")]),
    ([], (), 0, []),
], ids=["only-nonempty-settled-envs", "rejected-update-not-counted", "empty-queue"])
def test_clean_settled_env(fake_queue, jobs, rejected, count, calls):
    queue = fake_queue(jobs, rejected)
    assert clean_settled_env(queue) == count
    assert queue.calls == calls
