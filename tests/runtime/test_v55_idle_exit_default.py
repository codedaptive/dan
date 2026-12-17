# codechi:test zit
"""Session and supervisor read the same idle limit, expressed in different units."""

import pytest
from dan.runtime.session import Session
from dan.runtime.supervisor import Supervisor


@pytest.mark.parametrize("limit,hours", [(None, 1.0), ("0.5", 0.5)])
def test_idle_exit_default(runtime_session, limit, hours):
    ports = runtime_session.ports
    if limit is not None:
        ports.env["CT_EXIT_HOURS"] = limit
    assert Session(ports).EXIT_AFTER_H == hours
    assert Supervisor(ports).EXIT_AFTER == hours * 3600
