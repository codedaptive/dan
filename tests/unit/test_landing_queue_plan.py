from pathlib import Path
from types import SimpleNamespace

from dan.landing.queue import plan
from dan.testing.landing_queue import queue_ports
from landing_cases import assert_slot_command, bind_zone_tool


def test_repo_test_steps_ignores_cargo_leg():
    ports = queue_ports(Path('/tree/suite'))
    bind_zone_tool(ports)
    ports.files.write_text(Path('/tree/suite/test_a.py'), '')
    real = ports.zone_tool()
    ports.zone_tool = lambda: SimpleNamespace(
        plan_legs=lambda path, rel, owned, group, kinds: (
            [('py', 'suite/test_a.py'), ('cargo', 'crates/atlas', ('api',))], [], [])
        if rel == 'suite' else real.plan_legs(path, rel, owned, group, kinds),
        root_plan=real.root_plan, real_rel=real.real_rel, scope_dirs=real.scope_dirs,
    )
    ports.here = Path('/tools')
    steps = plan.repo_test_steps('/tree', 'suite', 'unit', 'land', 'zone-tool', ports=ports)
    assert [name for name, _ in steps] == ['unit tests (suite)']
    assert_slot_command(steps[0][1], ports.here / 'codeteam-slot',
                        "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite/test_a.py || rc=1; exit $rc'", 'land')
