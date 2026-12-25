# codechi:test zut
import pytest

from dan.paths.folder_record import folder_record
from dan.paths.wuji_folder_record import WujiFolderRecord


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            '{"kind": "request", "zone": "shared", "work_order_paths": ["lib/a.py", "tests/a.py"], '
            '"needed_paths": ["docs/a.md"]}',
            WujiFolderRecord(
                kind="request",
                zone="shared",
                work_order_paths=("lib/a.py", "tests/a.py"),
                needed_paths=("docs/a.md",),
            ),
            id="request",
        ),
        pytest.param(
            '{"kind": "zone", "zone": "deck", "work_order_paths": ["lib/deck.py"], '
            '"needed_paths": ["docs/deck.md", "tools/deck"]}',
            WujiFolderRecord(
                kind="zone",
                zone="deck",
                work_order_paths=("lib/deck.py",),
                needed_paths=("docs/deck.md", "tools/deck"),
            ),
            id="zone",
        ),
        pytest.param(
            '{"kind": "attempt", "zone": "buildq"}',
            WujiFolderRecord(kind="attempt", zone="buildq", work_order_paths=(), needed_paths=()),
            id="attempt-without-path-keys",
        ),
    ],
)
def test_folder_record(text, expected):
    assert folder_record(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param('{', id="invalid-json"),
        pytest.param('[]', id="array-record"),
        pytest.param('"x"', id="string-record"),
        pytest.param('3', id="number-record"),
        pytest.param('{"kind": "request", "zone": "shared", "work_order_paths": "a"}', id="work-order-string"),
        pytest.param('{"kind": "request", "zone": "shared", "work_order_paths": null}', id="work-order-null"),
        pytest.param('{"kind": "request", "zone": "shared", "work_order_paths": {}}', id="work-order-object"),
        pytest.param('{"kind": "request", "zone": "shared", "needed_paths": "a"}', id="needed-string"),
        pytest.param('{"kind": "request", "zone": "shared", "needed_paths": null}', id="needed-null"),
        pytest.param('{"kind": "request", "zone": "shared", "needed_paths": {}}', id="needed-object"),
        pytest.param('{"kind": "request", "zone": "shared", "work_order_paths": ["a", 3]}', id="work-order-number-element"),
        pytest.param('{"kind": "request", "zone": "shared", "needed_paths": ["b", null]}', id="needed-null-element"),
        pytest.param('{"zone": "shared"}', id="kind-absent"),
        pytest.param('{"kind": "other", "zone": "shared"}', id="kind-other"),
        pytest.param('{"kind": "request"}', id="zone-absent"),
        pytest.param('{"kind": "request", "zone": null}', id="zone-null"),
        pytest.param('[' * 100000, id="deep-nesting"),
    ],
)
def test_folder_record_refused(text):
    with pytest.raises(ValueError):
        folder_record(text)
