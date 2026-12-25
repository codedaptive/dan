# codechi:test zut
import os
import secrets

import pytest

from dan.program.zone import land_zone, zone_ports


@pytest.mark.parametrize("render", [repr, str], ids=["repr", "str"])
def test_localzone_environment_is_not_in_representation(monkeypatch, render):
    token = secrets.token_hex(16)
    monkeypatch.setattr(os, "environ", {
        "HOME": "/synthetic-home",
        "PATH": "/synthetic-path",
        "ZONE_REPR_SENTINEL": token,
    })
    ports = zone_ports()
    present = token in ports.env.values()
    leaked = token in render(ports)
    leaked_names = ["LocalZone"] if leaked else []
    leaked_names.extend(
        name for name, value in vars(land_zone()).items() if token in render(value)
    )
    del ports
    assert present
    assert not leaked_names
