# codechi:test zut
import pytest

from dan.paths.folder_record import folder_record
from dan.paths.wuji_folder_record import WujiFolderRecord


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            '{"kind": "request", "zone": "shared", "work_order_paths": ["lib/a.py", "tests/a.py"], '
            '"needed_paths": ["docs/a.md"], "base": "0123456789abcdef0123456789abcdef01234567"}',
            WujiFolderRecord(
                kind="request",
                zone="shared",
                work_order_paths=("lib/a.py", "tests/a.py"),
                needed_paths=("docs/a.md",),
                base="0123456789abcdef0123456789abcdef01234567",
            ),
            id="request",
        ),
        pytest.param(
            '{"kind": "zone", "zone": "deck", "work_order_paths": ["lib/deck.py"], '
            '"needed_paths": ["docs/deck.md", "tools/deck"], "base": "abcdef0123456789abcdef0123456789abcdef01"}',
            WujiFolderRecord(
                kind="zone",
                zone="deck",
                work_order_paths=("lib/deck.py",),
                needed_paths=("docs/deck.md", "tools/deck"),
                base="abcdef0123456789abcdef0123456789abcdef01",
            ),
            id="zone",
        ),
        pytest.param(
            '{"kind": "attempt", "zone": "buildq", "base": "fedcba9876543210fedcba9876543210fedcba98"}',
            WujiFolderRecord(
                kind="attempt", zone="buildq", work_order_paths=(), needed_paths=(),
                base="fedcba9876543210fedcba9876543210fedcba98",
            ),
            id="attempt-without-path-keys",
        ),
        pytest.param(
            '{"kind": "attempt", "zone": "buildq"}',
            WujiFolderRecord(kind="attempt", zone="buildq", work_order_paths=(), needed_paths=(), base=None),
            id="base-absent",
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
        pytest.param('{"kind": "request", "zone": "shared", "base": null}', id="base-null"),
        pytest.param('{"kind": "request", "zone": "shared", "base": 123}', id="base-number"),
        pytest.param(
            '{"kind": "request", "zone": "shared", "base": "0123456789abcdef0123456789abcdef0123456"}',
            id="base-39-hex",
        ),
        pytest.param(
            '{"kind": "request", "zone": "shared", "base": "0123456789abcdef0123456789abcdef012345678"}',
            id="base-41-hex",
        ),
        pytest.param(
            '{"kind": "request", "zone": "shared", "base": "ABCDEF0123456789ABCDEF0123456789ABCDEF01"}',
            id="base-uppercase-hex",
        ),
        pytest.param('[' * 100000, id="deep-nesting"),
    ],
)
def test_folder_record_refused(text):
    with pytest.raises(ValueError):
        folder_record(text)


def test_record_name():
    from dan.paths.record_name import RECORD_NAME

    assert RECORD_NAME == "wuji-folder.json"
