import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_bisect_batch import bisect_batch


def test_empty_batch_does_not_call_callbacks():
    calls = []
    assert bisect_batch([], lambda x: calls.append(x), lambda x: calls.append(x),
                        lambda x: calls.append(x)) is True
    assert calls == []


def test_all_pass_lands_whole_batch_once():
    calls = []
    def test(items):
        calls.append(("test", items))
        return True, items
    def land(items):
        calls.append(("land", items))
        return True
    assert bisect_batch(["a", "b", "c"], test, land, lambda x: calls.append(("back", x))) is True
    assert calls == [("test", ["a", "b", "c"]), ("land", ["a", "b", "c"])]


def test_bisects_in_order_and_sends_failing_singleton_back():
    calls = []
    def test(items):
        calls.append(("test", items))
        return "c" not in items, items
    def land(items):
        calls.append(("land", items))
        return True
    assert bisect_batch(["a", "b", "c", "d"], test, land,
                        lambda item: calls.append(("back", item))) is True
    assert calls == [("test", ["a", "b", "c", "d"]), ("test", ["a", "b"]),
                     ("land", ["a", "b"]), ("test", ["c", "d"]), ("test", ["c"]),
                     ("back", "c"), ("test", ["d"]), ("land", ["d"])]


def test_failed_landing_stops_before_testing_second_half():
    calls = []
    def test(items):
        calls.append(("test", items))
        return len(items) == 1, items
    def land(items):
        calls.append(("land", items))
        return False
    assert bisect_batch(["a", "b"], test, land, lambda item: calls.append(("back", item))) is False
    assert calls == [("test", ["a", "b"]), ("test", ["a"]), ("land", ["a"])]


def test_conflict_dropped_by_test_is_not_split_or_landed():
    calls = []
    def test(items):
        calls.append(("test", items))
        return (False, ["a", "c"]) if len(items) == 3 else (True, items)
    def land(items):
        calls.append(("land", items))
        return True
    assert bisect_batch(["a", "b", "c"], test, land, lambda x: calls.append(("back", x))) is True
    assert calls == [("test", ["a", "b", "c"]), ("test", ["a"]), ("land", ["a"]),
                     ("test", ["c"]), ("land", ["c"])]


def test_no_kept_items_stops_without_landing_or_send_back():
    calls = []
    assert bisect_batch(["a"], lambda items: (False, []),
                        lambda items: calls.append(("land", items)),
                        lambda item: calls.append(("back", item))) is True
    assert calls == []
