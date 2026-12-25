# codechi:test zit
import json

import pytest
from dan.paths.env_name import env_name
from dan.zone.widen_request import widen_request


@pytest.mark.parametrize("ticket, verified, expected_calls", [
    pytest.param("20990101-000000-abcdef", False, ["check", "widen"], id="bare"),
    pytest.param("", False, ["check", "widen"], id="empty"),
    pytest.param("20990101-000000-abcdef", True, [], id="verified"),
])
def test_build_ticket_widens_unless_verified(request_tree, zone_ports, live_zone_pid, ticket, verified, expected_calls, observe_land):
    root, manifest = request_tree
    zone_ports.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
    if verified:
        zone_ports.files.ensure_folder(zone_ports.queue)
        zone_ports.files.write_atomic(zone_ports.queue / f"{ticket}.json", json.dumps({
            "ticket": ticket, "kind": "test", "state": "running", "pid": 42, "fallback": True,
            "pid_stamp": zone_ports.clock.now(),
        }))
    calls = observe_land(zone_ports, root, manifest)
    processes = set(zone_ports.proc.processes)
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == expected_calls
    assert len(set(zone_ports.proc.processes) - processes) == len(expected_calls)
