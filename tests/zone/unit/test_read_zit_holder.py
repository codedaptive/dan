# codechi:test zut
import pytest

from dan.zone.read_zit_holder import read_zit_holder


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param('{"pid": 4321, "command": "codeteam-land zit z"}',
                     (4321, "codeteam-land zit z"), id="good-record"),
        pytest.param('{"pid": 4321}', (4321, ""), id="command-absent"),
        pytest.param('{"pid": 4321, "command": 7}', (4321, ""), id="command-number"),
        pytest.param('{"pid": 4321, "command": null}', (4321, ""), id="command-null"),
        pytest.param('{not json', None, id="bad-json"),
        pytest.param('[' * 100000, None, id="deep-nesting"),
        pytest.param('[1, 2]', None, id="not-object"),
        pytest.param('{"pid": "4321"}', None, id="pid-string"),
        pytest.param('{"pid": true, "command": "codeteam-land zit z"}', None, id="pid-bool"),
        pytest.param(None, None, id="unreadable-file"),
    ],
)
def test_read_zit_holder(zone_ports, tmp_path, text, expected):
    path = tmp_path / "holder.lock"
    if text is not None:
        zone_ports.files.write_text(path, text)
    assert read_zit_holder(zone_ports.files, path) == expected
