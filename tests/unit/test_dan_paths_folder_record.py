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
