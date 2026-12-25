# codechi:test zit
import pytest

from dan.buildq.slot.client import command
from dan.buildq.slot.slot_always import SlotAlways
from dan.paths.ticket_env import TicketEnv
from dan.testing.buildq import child, process_listing


@pytest.mark.parametrize('case,expected_turns', [
    pytest.param('held', ['cargo', 'cargo'], id='held-alone-takes-turn'),
    pytest.param('unverified', ['cargo', 'cargo'], id='unverified-ticket'),
    pytest.param('verified', [], id='verified-ticket'),
    pytest.param('fallback', [], id='fallback-run'),
])
@pytest.mark.parametrize('tool,calls,expected', [
    pytest.param('cargo', [['build'], ['test']], ['build', 'test'], id='cargo'),
    pytest.param('swift', [['build', '-j', '2'], ['test', '-j', '2']],
                 ['build -j 2', 'test -j 2'], id='swift'),
    pytest.param('xcodebuild', [['-scheme', 'S', 'build', '-jobs', '2'],
                               ['-scheme', 'S', 'test', '-jobs', '2']],
                 ['-scheme S build -jobs 2', '-scheme S test -jobs 2'], id='xcodebuild'),
])
def test_nested_builds_use_parent_slot(ports, world, tmp_path, case, expected_turns, tool, calls, expected):
    stub = tmp_path / 'stub'
    ports.files.ensure_folder(stub)
    fake = stub / tool
    ports.files.write_atomic(fake, tool, mode=0o755)
    ports.env.update({'PATH': str(stub), 'CODETEAM_QUEUE_DIR': str(world.q)})
    if case == 'held':
        ports.env[TicketEnv.HELD] = '1'
    else:
        ports.env[TicketEnv.RUNNER_TICKET] = 'ticket-1'
    if case in ('verified', 'fallback'):
        holder = child(ports.proc, 0, 60)
        ports.pid = child(ports.proc, 0, 60)
        ports.proc.processes[ports.pid].parent = holder
        process_listing(ports.proc)
        if case == 'fallback':
            world.put('ticket-1', state='running', pid=holder, fallback=True, started=ports.clock.now())
        else:
            world.put('ticket-1', kind='slot', state='running', pid=holder)
    world.files.lock(world.q / '.runner.lock')
    world.write(world.beat, {'beat': ports.clock.now()})
    ports.env['CODETEAM_BUILDQ_TICK'] = '0.1'
    commands = []
    for index, args in enumerate(calls):
        ports.ticket_suffix = lambda: str(index)
        if expected_turns:
            def grant():
                for path in world.files.glob(world.q, '*.json'):
                    row = world.read(path.stem)
                    if row['state'] == 'queued':
                        world.write(path, row | {'state': 'running', 'started': ports.clock.now()})
            ports.clock.call_later(0.5, grant)
        commands.append(command(ports, tool, args))
    assert [' '.join(argv[argv.index(str(fake)) + 1:]) for argv in commands] == expected
    files = world.files.glob(world.q, '*.json')
    assert len(files) == (len(calls) if expected_turns else 1 if case in ('verified', 'fallback') else 0)
    if expected_turns:
        assert all(argv[0] == ports.python and 'run_tool.py' in argv[1] for argv in commands)
    elif tool == 'xcodebuild':
        assert all(argv[:2] == [ports.python, str(ports.root / 'bin/buildq/slot/xcodebuild_watch.py')] for argv in commands)
    else:
        assert all(argv[0] == str(fake) for argv in commands)


@pytest.mark.parametrize('jin2,always,fallback,related,stamp,holder,ticket_key,expected_calls', [
    pytest.param(True, False, False, True, 0, 'live', TicketEnv.RUNNER_TICKET, [], id='jin2-ancestor'),
    pytest.param(False, False, False, True, 0, 'live', TicketEnv.RUNNER_TICKET, ['ccjin'], id='ordinary-ancestor'),
    pytest.param(True, False, False, False, 0, 'live', TicketEnv.RUNNER_TICKET, ['ccjin'], id='jin2-unrelated'),
    pytest.param(True, False, False, True, -10, 'live', TicketEnv.RUNNER_TICKET, ['ccjin'], id='jin2-reused-pid'),
    pytest.param(True, False, False, True, 0, 'none', TicketEnv.RUNNER_TICKET, ['ccjin'], id='jin2-no-pid'),
    pytest.param(False, True, False, True, 0, 'live', TicketEnv.RUNNER_TICKET, [], id='always-ancestor'),
    pytest.param(False, True, False, False, 0, 'live', TicketEnv.RUNNER_TICKET, ['ccjin'], id='always-unrelated'),
    pytest.param(False, True, False, True, 0, 'live', TicketEnv.TICKET, [], id='always-slot-ticket'),
    pytest.param(False, False, True, True, 0, 'live', TicketEnv.RUNNER_TICKET, [], id='fallback-ancestor'),
    pytest.param(False, False, True, True, -10, 'live', TicketEnv.RUNNER_TICKET, ['ccjin'], id='fallback-reused-pid'),
    pytest.param(False, False, True, False, 0, 'live', TicketEnv.RUNNER_TICKET, ['ccjin'], id='fallback-unrelated'),
    pytest.param(False, False, True, True, 0, 'dead', TicketEnv.RUNNER_TICKET, ['ccjin'], id='fallback-dead-holder'),
])
def test_ccjin_uses_only_its_own_runner_ticket(ports, world, jin2, always, fallback, related, stamp, holder,
                                               ticket_key, expected_calls):
    job_pid = child(ports.proc, 0, 60)
    middle = child(ports.proc, 0, 60)
    ports.proc.processes[middle].parent = job_pid if related else 1
    ports.pid = child(ports.proc, 0, 60)
    ports.proc.processes[ports.pid].parent = middle
    if holder == 'dead':
        ports.proc.processes[job_pid].ends = ports.clock.monotonic()
    process_listing(ports.proc)
    world.put('ticket-1', state='running', jin2=jin2, fallback=fallback, pid=job_pid if holder != 'none' else None,
              started=ports.clock.now() + stamp, **{SlotAlways.JOB_FLAG: always})
    ports.env.update({'ZONE_CCJIN': '/tools/ccjin', 'CODETEAM_QUEUE_DIR': str(world.q), ticket_key: 'ticket-1'})
    world.files.lock(world.q / '.runner.lock')
    world.write(world.beat, {'beat': ports.clock.now()})
    ports.env['CODETEAM_BUILDQ_TICK'] = '0.1'
    def grant():
        for path in world.files.glob(world.q, '*.json'):
            if path.stem != 'ticket-1':
                row = world.read(path.stem)
                world.write(path, row | {'state': 'running', 'started': ports.clock.now()})
    ports.clock.call_later(0.5, grant)
    args = ['prove', '--level', 'zut']
    argv = command(ports, 'ccjin', args)
    if expected_calls:
        assert argv[0] == ports.python and 'run_tool.py' in argv[1]
        assert argv[3:] == ['/tools/ccjin', *args]
        assert len(world.files.glob(world.q, '*.json')) == 1 + len(expected_calls)
    else:
        assert argv == ['/tools/ccjin', *args]
        assert len(world.files.glob(world.q, '*.json')) == 1
