# codechi:test zut
import pytest

from dan.zone.hang_tree_sample import HangTreeSample
from dan.zone.hang_sample import hang_sample
from dan.zone.load_span import LoadSpan


@pytest.mark.parametrize("polls", [
    pytest.param([
        (False, True, {7: 2.5}, {7: 2.5}, 1, 2),
        (True, True, {7: 3.5}, {7: 3.5}, 2, 3),
    ], id="prompt-samples"),
    pytest.param([
        (False, True, None, None, 1, 2),
    ], id="unknown-sample"),
    pytest.param([
        (False, False, {7: 2.5}, None, 1, 2),
        (False, False, None, None, 1, 3),
        (False, False, None, None, 1, 4),
        (True, True, {7: 9.0}, {7: 9.0}, 2, 5),
    ], id="in-flight-then-fresh"),
])
def test_hang_sample(polls):
    futures = []

    class Future:
        def __init__(self, value, completes_in_wait):
            self.value = value
            self.ready = False
            self.completes_in_wait = completes_in_wait
            self.timeouts = []

        def done(self):
            return self.ready

        def result(self, timeout=None):
            self.timeouts.append(timeout)
            if not self.ready and not self.completes_in_wait:
                raise TimeoutError
            self.ready = True
            return self.value

    def start(fn):
        future = Future(fn(), new_done)
        futures.append(future)
        return future

    load = LoadSpan(lambda: 1.0)
    tree = HangTreeSample(lambda: new_value, 0.25, start=start)
    for previous_done, new_done, new_value, expected, starts, count in polls:
        before = len(futures)
        if futures:
            futures[-1].ready = previous_done
        assert hang_sample(load, tree) == expected
        assert len(futures) == starts
        assert load.count == count
        if starts > before:
            assert 0.25 in futures[-1].timeouts
