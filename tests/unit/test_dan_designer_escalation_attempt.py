# codechi:test zut
from pathlib import Path

import pytest

from dan.manifest.designer_escalation_attempt import designer_escalation_attempt
from dan.model.errors import JjError


@pytest.mark.parametrize(
    "manifest, expected",
    [
        pytest.param({}, 4, id="default-absent-table"),
        pytest.param({"work_orders": {}}, 4, id="default-absent-setting"),
        pytest.param({"work_orders": {"designer_escalation_attempt": 1}}, 1, id="positive-one"),
        pytest.param({"work_orders": {"designer_escalation_attempt": 7}}, 7, id="positive-seven"),
        pytest.param({"work_orders": {"designer_escalation_attempt": 0}}, None, id="zero"),
        pytest.param({"work_orders": {"designer_escalation_attempt": -1}}, None, id="negative"),
        pytest.param({"work_orders": {"designer_escalation_attempt": True}}, None, id="bool"),
        pytest.param({"work_orders": {"designer_escalation_attempt": "4"}}, None, id="string"),
        pytest.param({"work_orders": {"designer_escalation_attempt": 4.0}}, None, id="float"),
    ],
)
def test_designer_escalation_attempt(manifest, expected):
    path = Path("teams/example.toml")
    if expected is None:
        with pytest.raises(JjError) as error:
            designer_escalation_attempt(manifest, path)
        assert str(path) in str(error.value)
        assert "designer_escalation_attempt" in str(error.value)
    else:
        assert designer_escalation_attempt(manifest, path) == expected
