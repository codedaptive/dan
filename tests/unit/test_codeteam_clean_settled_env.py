import pytest

from codeteam_clean_settled_env import clean_settled_env


class FakeQueue:
    def __init__(self, jobs, rejected=()):
        self.jobs = jobs
        self.rejected = rejected
        self.calls = []

    def all(self):
        return self.jobs

    def update(self, ticket, change, expect=None):
        self.calls.append((ticket, change, expect))
        return None if ticket in self.rejected else {"ticket": ticket, **change}


def job(ticket, state, env={"JOBENV_FAKE": "x"}):
    return {"ticket": ticket, "state": state, "env": env}


@pytest.mark.parametrize("jobs, rejected, count, calls", [
    ([job("D", "done"), job("B", "broken"), job("Q", "queued"), job("R", "running"), job("E", "done", {}),
      {"ticket": "N", "state": "broken"}], (), 2, [("D", {"env": {}}, "done"), ("B", {"env": {}}, "broken")]),
    ([job("D", "done"), job("B", "broken")], ("D",), 1, [("D", {"env": {}}, "done"), ("B", {"env": {}}, "broken")]),
    ([], (), 0, []),
], ids=["only-nonempty-settled-envs", "rejected-update-not-counted", "empty-queue"])
def test_clean_settled_env(jobs, rejected, count, calls):
    queue = FakeQueue(jobs, rejected)
    assert clean_settled_env(queue) == count
    assert queue.calls == calls
