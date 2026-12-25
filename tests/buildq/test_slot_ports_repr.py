from pathlib import Path

import pytest
from dan.buildq.dependencies import Ports, SlotPorts

ENV = {"SECRET_X": "synthetic-value-123"}

SLOT_FIELDS = dict(
    files=None, clock=None, proc=None, launchd=None, git=None, ting_index=None, rules=None,
    root=Path("/r"), home=Path("/h"), cwd=Path("/c"), env=ENV, pid=1, uid=2, python="py",
    ticket_suffix=None, expand=None, report=None,
)
PORTS_FIELDS = dict(SLOT_FIELDS, jin=None, panes=None, cores=3, priority=4, emit=None)


@pytest.mark.parametrize("cls, fields", [(SlotPorts, SLOT_FIELDS), (Ports, PORTS_FIELDS)])
def test_repr_names_no_env(cls, fields):
    text = repr(cls(**fields))
    assert "SECRET_X" not in text
    assert "synthetic-value-123" not in text
    assert "python='py'" in text
    assert cls(**fields) == cls(**fields)
    assert cls(**fields) != cls(**dict(fields, env={"OTHER": "x"}))
