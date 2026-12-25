import pytest
from dan.buildq.dependencies import Ports, SlotPorts

from slot_ports_cases import PORTS_FIELDS, SLOT_FIELDS


@pytest.mark.parametrize("cls, fields", [(SlotPorts, SLOT_FIELDS), (Ports, PORTS_FIELDS)])
def test_repr_names_no_env(cls, fields):
    text = repr(cls(**fields))
    assert "SECRET_X" not in text
    assert "synthetic-value-123" not in text
    assert "python='py'" in text
    assert cls(**fields) == cls(**fields)
    assert cls(**fields) != cls(**dict(fields, env={"OTHER": "x"}))
