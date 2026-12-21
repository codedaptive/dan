# codechi:test zut
import pytest

from dan.manifest.validate_command import validate_command


@pytest.mark.parametrize(
    ("manifest", "expected"),
    [
        pytest.param({"validate": "make validate", "land": {"enabled": True}}, "make validate", id="present"),
        pytest.param({"land": {"enabled": True}}, None, id="absent"),
        pytest.param({"land": {"validate": {"cmd": "make validate"}}}, None, id="land-table-only"),
        pytest.param({"land": {"validate": "make validate"}}, None, id="land-string-only"),
        pytest.param({"validate": ["make", "validate"]}, None, id="non-string"),
        pytest.param({"validate": "   "}, None, id="blank"),
    ],
)
def test_validate_command(manifest, expected):
    assert validate_command(manifest) == expected
