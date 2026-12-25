# codechi:test zut
import sys

from dan.model.process import Result
from dan.program.zone_rules import ZoneRules
from dan.testing.zone import fake_ports
from dan.zone.ports import Ports


def test_fake_ports(tmp_path):
    calls = []

    def child_a(ports, call):
        calls.append(("a", ports))
        return 0, Result(0)

    def child_b(ports, call):
        calls.append(("b", ports))
        return 0, Result(0)

    env = {"HOME": str(tmp_path)}
    first = fake_ports(tmp_path, env, ZoneRules, Ports, child=child_a)
    second = fake_ports(tmp_path, env, ZoneRules, Ports, shared=first, child=child_b)
    second.proc.start_job([sys.executable])
    assert len(calls) == 1
    assert calls[0][0] == "b"
    assert calls[0][1] is second
