from itertools import repeat

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet
from dan.ports.moot_call import moot_call


class ScriptedNet(FakeNet):
    def __init__(self, clock, answers):
        super().__init__(clock)
        self.answers = iter(answers)

    def _request(self, method, url, body, timeout, headers):
        answer, delay = next(self.answers)
        self.routes.pop((method, url), None)
        if isinstance(answer, Exception):
            self.requests.append((method, url, body, dict(headers or {}), timeout))
            raise answer
        if answer is not None:
            self.route(method, url, answer, delay=delay)
        return super()._request(method, url, body, timeout, headers)


@pytest.fixture
def moot_script():
    def make(answers, clock=None):
        scripted = answers if isinstance(answers, list) else repeat((answers, 0))
        return ScriptedNet(clock or FakeClock(), scripted), moot_call

    return make
