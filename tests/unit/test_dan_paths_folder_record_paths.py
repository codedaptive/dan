# codechi:test zut
import pytest

from dan.paths.wuji import folder_record_paths


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            '{"kind": "request", "zone": "shared", "work_order_paths": ["Cargo.lock", "a/x.txt"], '
            '"needed_paths": ["tools/AGENTS.md"]}',
            ["Cargo.lock", "a/x.txt", "tools/AGENTS.md"],
            id="both-in-order",
        ),
        pytest.param('{"kind": "request", "zone": "shared"}', [], id="no-keys"),
        pytest.param('{"kind": "zone", "zone": "shared", "work_order_paths": ["a"]}', ["a"], id="work-order-only"),
        pytest.param('{"kind": "attempt", "zone": "shared", "needed_paths": ["b"]}', ["b"], id="needed-only"),
    ],
)
def test_folder_record_paths_accepted(text, expected):
    assert folder_record_paths(text) == expected


def test_folder_record_paths_refused():
    with pytest.raises(ValueError):
        folder_record_paths('{"kind": "other", "zone": "shared"}')
