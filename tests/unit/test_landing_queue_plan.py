from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from dan.landing.queue import plan
from dan.testing.landing_queue import queue_ports
from landing_cases import assert_slot_command, bind_zone_tool


def test_bind_zone_tool_forwards_tracked_files_to_current_index():
    ports = SimpleNamespace(files=queue_ports().files)
    bind_zone_tool(ports)
    zone_ports = ports.zone_ports()
    assert hasattr(zone_ports, 'git')

    ports.git_index = SimpleNamespace(files=Mock(return_value=['suite/test_a.py']))
    assert zone_ports.git.files('/tree', paths=('suite',)) == ['suite/test_a.py']
    ports.git_index.files.assert_called_once_with('/tree', paths=('suite',))

    ports.git_index = SimpleNamespace(files=Mock(return_value=['crates/atlas/lib.rs']))
    assert zone_ports.git.files('/other', paths=('crates/atlas', 'shared')) == ['crates/atlas/lib.rs']
    ports.git_index.files.assert_called_once_with('/other', paths=('crates/atlas', 'shared'))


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
