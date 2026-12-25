# codechi:test zut
import pytest

from dan.paths.wuji import folder_record_paths


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            '{"work_order_paths": ["Cargo.lock", "a/x.txt"], "needed_paths": ["tools/AGENTS.md"]}',
            ["Cargo.lock", "a/x.txt", "tools/AGENTS.md"],
            id="both-in-order",
        ),
        pytest.param('{}', [], id="no-keys"),
        pytest.param('{"kind": "request", "work_order_paths": ["a"]}', ["a"], id="work-order-only"),
        pytest.param('{"zone": "shared", "needed_paths": ["b"]}', ["b"], id="needed-only"),
    ],
)
def test_folder_record_paths_accepted(text, expected):
    assert folder_record_paths(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param('{', id="invalid-json"),
        pytest.param('[]', id="array-record"),
        pytest.param('"x"', id="string-record"),
        pytest.param('3', id="number-record"),
        pytest.param('{"work_order_paths": "a"}', id="work-order-string"),
        pytest.param('{"work_order_paths": null}', id="work-order-null"),
        pytest.param('{"work_order_paths": {}}', id="work-order-object"),
        pytest.param('{"needed_paths": "a"}', id="needed-string"),
        pytest.param('{"needed_paths": null}', id="needed-null"),
        pytest.param('{"needed_paths": {}}', id="needed-object"),
        pytest.param('{"work_order_paths": ["a", 3]}', id="work-order-number-element"),
        pytest.param('{"needed_paths": ["b", null]}', id="needed-null-element"),
    ],
)
def test_folder_record_paths_refused(text):
    with pytest.raises(ValueError):
        folder_record_paths(text)
