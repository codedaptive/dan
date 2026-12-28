# codechi:test zut
import pytest

from dan.runtime.request_commits import request_commits


@pytest.mark.parametrize("entries,expected", [
    pytest.param([("a", ["rwt-job"])], (["a"], []), id="exact-match"),
    pytest.param([("a", []), ("b", ["rwt-job"]), ("c", ["rwt-other"]),
                  ("d", ["rwt-job"]), ("e", [])],
                 (["b", "d"], ["a", "c", "e"]), id="mixed-order"),
    pytest.param([("a", ["rwt-jobx"])], ([], ["a"]), id="prefix-not-match"),
    pytest.param([("a", ["xrwt-job"]), ("b", ["rwt-other"])],
                 ([], ["a", "b"]), id="suffix-and-other-not-match"),
    pytest.param([("a", ["rwt-other", "rwt-job", "rwt-another"])],
                 (["a"], []), id="multiple-values"),
    pytest.param([], ([], []), id="empty"),
    pytest.param([("a", []), ("b", ["rwt-other"])], ([], ["a", "b"]), id="none-own"),
])
def test_request_commits(entries, expected):
    assert request_commits(entries, "job") == expected
