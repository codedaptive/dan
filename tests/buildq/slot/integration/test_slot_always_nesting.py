# codechi:test zit
import copy

from dan.buildq.slot.client import command
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.run_always import run_always
from dan.buildq.slot.ticket_env import TicketEnv
from dan.model.process import Result
from dan.testing.buildq import child, process_listing


def test_nested_always_and_ccjin_share_one_slot(ports, world):
    folder = ports.home / 'tools'
    ports.files.ensure_folder(folder)
    outer, inner = folder / 'validate', folder / 'nested'
    for tool in (outer, inner):
        ports.files.write_atomic(tool, tool.name, mode=0o700)
    ports.env.update(PATH=str(folder), ZONE_CCJIN='/tools/ccjin', CODETEAM_BUILDQ_TICK='0.1')
    ports.pid = child(ports.proc, 0, 60)
    process_listing(ports.proc)
    world.files.lock(world.q / '.runner.lock')
    world.write(world.beat, {'beat': ports.clock.now()})
    reports, calls = [], []
    ports.report = reports.append

    def grant():
        path, = world.files.glob(world.q, '*.json')
        row = world.read(path.stem)
        world.write(path, row | {'state': 'running', 'started': ports.clock.now()})

    def nested(call):
        path, = world.files.glob(world.q, '*.json')
        assert call.env[TicketEnv.TICKET] == path.stem
        calls.append('inner')
        return 0, Result(0)

    def validate(call):
        path, = world.files.glob(world.q, '*.json')
        assert world.read(path.stem)['state'] == 'running'
        assert call.env[TicketEnv.TICKET] == path.stem
        nested_ports = copy.copy(ports)
        nested_ports.env = call.env.copy()
        nested_ports.pid = child(ports.proc, 0, 60)
        ports.proc.processes[nested_ports.pid].parent = ports.pid
        assert run_always(nested_ports, ForwardSignals(nested_ports), ['--', str(inner)]) == 0
        assert world.files.glob(world.q, '*.json') == [path]
        args = ['prove', '--level', 'zut']
        assert command(nested_ports, 'ccjin', args) == ['/tools/ccjin', *args]
        assert world.files.glob(world.q, '*.json') == [path]
        calls.append('ccjin')
        return 0, Result(0)

    ports.proc.programs[str(outer)] = validate
    ports.proc.programs[str(inner)] = nested
    ports.clock.call_later(0.5, grant)
    assert run_always(ports, ForwardSignals(ports), ['--', str(outer)]) == 0
    path, = world.files.glob(world.q, '*.json')
    assert world.read(path.stem)['state'] == 'done'
    assert calls == ['inner', 'ccjin'] and reports == []
