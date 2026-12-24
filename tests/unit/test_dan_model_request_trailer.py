# codechi:test zut
import pytest

from dan.model.request_trailer import request_values


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        pytest.param("", [], id="empty"),
        pytest.param("rwt-a", ["rwt-a"], id="single"),
        pytest.param("rwt-a\n", ["rwt-a"], id="trailing-newline"),
        pytest.param("\nrwt-b\n", ["rwt-b"], id="surrounding-newlines"),
        pytest.param("rwt-a\nrwt-b\n", ["rwt-a", "rwt-b"], id="newline-separated"),
        pytest.param("rwt-a\x1frwt-b", ["rwt-a", "rwt-b"], id="unit-separator"),
        pytest.param(" rwt-a \x1f\x1f", ["rwt-a"], id="whitespace-and-empty"),
    ],
)
def test_request_values(field, expected):
    assert request_values(field) == expected
