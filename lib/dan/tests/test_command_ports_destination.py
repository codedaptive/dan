# codechi:test zut
from unittest.mock import Mock

import pytest

from dan.ports.cli import CommandPorts

FIELDS = ("files", "clock", "proc", "git", "env", "inbox", "out", "err", "open_team", "channels",
          "record_wait", "post", "zone_folders", "someone_inside", "route_away")


@pytest.mark.parametrize("extra,expected", [
    pytest.param({}, None, id="default-this-machine"),
    pytest.param({"destination": lambda manifest: "omega" if manifest == "/t/a.toml" else None},
                 "omega", id="given"),
])
def test_command_ports_destination(extra: dict, expected: str | None) -> None:
    ports = CommandPorts(**{name: Mock() for name in FIELDS}, **extra)
    assert ports.destination("/t/a.toml") == expected
