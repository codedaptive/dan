# codechi:test zut
import pytest

from dan.model.drop_free_openers import drop_free_openers


@pytest.mark.parametrize("text, expected", [
    pytest.param("https://h/~/user:pw here", "https://h/~/ here", id="tilde-mark-segment"),
    pytest.param("https://h/../user:pw here", "https://h/../ here", id="dot-dot-mark-segment"),
    pytest.param("https://h/user:pw#x here", "https://h/ here", id="fragment-ends-segment"),
    pytest.param("https://h/x/user:pw here", "https://h/x/user:pw here", id="deeper-segment-kept"),
    pytest.param("user:pw. https://h/x", "https://h/x", id="trailing-period-run-dropped"),
    pytest.param("failed user:pw https://h/x then x@y", "failed user:pw https://h/x then x@y",
                 id="at-after-colon-kept"),
    pytest.param("failed https://h/user:8080 here", "failed https://h/user:8080 here", id="digit-segment-kept"),
    pytest.param("https://h/us@er:pw here", "https://h/ here", id="at-before-segment-colon"),
])
def test_drop_free_openers(text, expected):
    assert drop_free_openers(text) == expected
