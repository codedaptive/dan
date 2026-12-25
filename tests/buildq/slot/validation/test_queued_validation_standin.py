# codechi:test validation
"""Stand-in for the native proof: real Dan 1.x and 2.x validation on one host queue, supplied by team dan after both squashes publish."""
import copy
import json
from pathlib import Path

import pytest

from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.run_always import run_always
from dan.buildq.slot.slot_always import SlotAlways
from dan.model.process import Result
from dan.paths.ticket_env import TicketEnv
from dan.testing.buildq import child, process_listing


@pytest.mark.parametrize('case', [
    pytest.param('shared', id='shared-budget-and-class-guarantees'),
    pytest.param('missing-runner', id='missing-runner'),
    pytest.param('deadline', id='deadline'),
])
def test_queued_validation_standin(ports, world, runner, case):
    ports.cwd = Path('/work/validation-modern')
    ports.git.init(str(ports.cwd))
    ports.pid = child(ports.proc, 0, 60)
    process_listing(ports.proc)
    ports.env.update(CODETEAM_SLOT_CLASS='land', CODETEAM_BUILDQ_TICK='0.1',
                     CODETEAM_BUILDQ_START_WAIT='0.3')
    tool = ports.home / 'validate'
    nested_tool = ports.home / 'nested-validate'
    for executable in (tool, nested_tool):
        ports.files.write_atomic(executable, executable.name, mode=0o700)
    reports, ran, nested_calls = [], [], []
    ports.report = reports.append

    def run_nested(call):
        nested_calls.append(call)
        return 0, Result(0)

    ports.proc.programs[str(nested_tool)] = run_nested

    def validate(call):
        ran.append(call)
        if case == 'shared':
            ticket = call.env[TicketEnv.TICKET]
            assert world.read('legacy')['state'] == 'running'
            assert world.read('legacy-extra')['state'] == 'queued'
            assert world.read(ticket)['state'] == 'running'
            assert world.read('legacy')['cost'] + world.read(ticket)['cost'] == 3
            before = world.files.glob(world.q, '*.json')
            nested = copy.copy(ports)
            nested.env = call.env.copy()
            nested.pid = child(ports.proc, 0, 60)
            ports.proc.processes[nested.pid].parent = ports.pid
            assert run_always(nested, ForwardSignals(nested), ['--', str(nested_tool)]) == 0
            assert len(nested_calls) == 1 and nested_calls[0].env[TicketEnv.TICKET] == ticket
            assert world.files.glob(world.q, '*.json') == before
        return 0, Result(0)

    ports.proc.programs[str(tool)] = validate
    if case == 'shared':
        ports.files.write_text(world.conf, 'budget=3\nslot_cost=1.5\n[classes.full]\nguaranteed=1\nceiling=0\n'
                                          '[classes.land]\nguaranteed=1\nceiling=0\n')
        for ticket in ('legacy', 'legacy-extra'):
            holder = child(ports.proc, 0, 60)
            row = {'ticket': ticket, 'kind': 'slot', 'class': 'full', 'key': 'slot validate',
                   'command': ['validate'], 'worktree': f'/work/{ticket}', 'env': {}, 'session': None,
                   'team': None, 'submitted': ports.clock.now() + (1 if ticket == 'legacy-extra' else 0),
                   'started': None, 'finished': None,
                   'pid': holder, 'state': 'queued', 'record': None, 'cost': None, 'estimated_start': None,
                   'warm_lock': None, 'test_flags': [], 'tool': 'validate', 'record_mtime': None,
                   'exit': None, 'result': None, 'reason': None, 'fallback': False, 'position': None}
            world.files.write_atomic(world.q / f'{ticket}.json', json.dumps(row))
        world.files.lock(world.q / '.runner.lock')
        world.write(world.beat, {'beat': ports.clock.now()})
        ports.clock.call_later(0.5, runner.tick)
    elif case == 'deadline':
        world.files.lock(world.q / '.runner.lock')
        world.write(world.beat, {'beat': ports.clock.now()})
    else:
        ports.env['CODETEAM_BUILDQ_LAUNCH'] = 'dead-runner'
        ports.proc.programs['dead-runner'] = lambda call: (0, Result(0))
    args = ['--', str(tool)]
    if case == 'deadline':
        args = [SlotAlways.DEADLINE_FLAG, '5', *args]
    status = run_always(ports, ForwardSignals(ports), args)
    if case == 'shared':
        assert status == 0 and len(ran) == 1 and reports == []
        assert world.read(ran[0].env[TicketEnv.TICKET])['state'] == 'done'
        assert world.read('legacy-extra')['state'] == 'queued'
    else:
        assert status == (SlotAlways.QUEUE_FAULT if case == 'missing-runner' else SlotAlways.DEADLINE)
        assert len(reports) == 1 and len(reports[0].splitlines()) == 1 and reports[0].startswith(SlotAlways.PREFIX)
        if case == 'missing-runner':
            assert 'did not start' in reports[0]
        assert not ran
