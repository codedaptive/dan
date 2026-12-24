# codechi:test zit
from pathlib import Path

import pytest

from dan.buildq.runner.runner_reconcile import SLOT_GONE
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.run_always import run_always
from dan.buildq.slot.slot_always import SlotAlways
from dan.buildq.slot.ticket_env import TicketEnv
from dan.model.process import Result
from dan.testing.buildq import child, process_listing


@pytest.mark.parametrize("case", [
    pytest.param("grant", id="grant"),
    pytest.param("path", id="bare-name-on-path"),
    pytest.param("local-bin", id="local-bin"),
    pytest.param("child-exit", id="child-exit-passes-through"),
    pytest.param("inherit", id="verified-ticket"),
    pytest.param("fallback-ticket", id="fallback-ticket-not-inherited"),
    pytest.param("stale", id="stale-ticket"),
    pytest.param("unrelated", id="unrelated-holder"),
    pytest.param("held", id="held-alone"),
    pytest.param("slash", id="relative-slash"),
    *(pytest.param(name, id=f"gated-{name}") for name in SlotAlways.GATED),
    pytest.param("missing", id="not-found"),
    pytest.param("separator", id="no-separator"),
    pytest.param("empty", id="empty-argv"),
    pytest.param("bad-deadline", id="bad-deadline"),
    pytest.param("fault", id="runner-refused"),
    pytest.param("deadline", id="deadline"),
    pytest.param("late-grant", id="late-grant"),
    pytest.param("late-grant-settle-fails", id="late-grant-settle-fails"),
    pytest.param("stopped-after-start", id="stopped-after-start"),
    pytest.param("twin", id="no-twin"),
])
def test_run_always(ports, world, runner, monkeypatch, case):
    ports.cwd = Path('/work/team-x/project')
    ports.git.init(str(ports.cwd))
    ports.env.update(PATH=str(ports.home / 'tools'),
                     CODETEAM_BUILDQ_TICK='1' if case in ('late-grant', 'late-grant-settle-fails') else '0.1',
                     CODETEAM_BUILDQ_START_WAIT='0.3')
    ports.files.ensure_folder(ports.home / 'tools')
    tool = ports.home / ('.local/bin' if case == 'local-bin' else 'tools') / 'validate'
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, 'validate', mode=0o700)
    ports.pid = child(ports.proc, 0, 60)
    process_listing(ports.proc)
    reports, calls = [], []
    ports.report = reports.append

    child_exit = SlotAlways.QUEUE_FAULT if case == 'child-exit' else 0 if case == 'stopped-after-start' else 9

    def run(call):
        calls.append(call)
        if case == 'stopped-after-start':
            path, = world.files.glob(world.q, '*.json')
            row = world.read(path.stem)
            assert row['state'] == 'running'
            world.write(path, row | {'state': 'done', 'exit': 'unknown', 'finished': ports.clock.now()})
        return 3, Result(child_exit)

    ports.proc.programs[str(tool)] = run
    old = None
    if case in ('inherit', 'stale', 'unrelated', 'twin', 'fallback-ticket'):
        holder = child(ports.proc, 0, 60)
        if case != 'unrelated':
            ports.proc.processes[ports.pid].parent = holder
        old = world.put('outer', kind='slot', state='done' if case == 'stale' else
                        'queued' if case == 'twin' else 'running', pid=holder,
                        command=[str(tool), 'check'], worktree=str(ports.cwd), fallback=case == 'fallback-ticket')
        if case != 'twin':
            ports.env[TicketEnv.TICKET] = 'outer'
    if case == 'held':
        ports.env[TicketEnv.HELD] = '1'
    if case not in ('fault', 'fallback-ticket'):
        world.files.lock(world.q / '.runner.lock')
        world.write(world.beat, {'beat': ports.clock.now()})
    else:
        ports.env['CODETEAM_BUILDQ_LAUNCH'] = 'dead-runner'
        ports.proc.programs['dead-runner'] = lambda call: (0, Result(0))

    refused = case in ('slash', 'missing', 'separator', 'empty', 'bad-deadline', *SlotAlways.GATED)
    args = ['--', 'validate' if case in ('path', 'local-bin') else str(tool), 'check']
    if case in SlotAlways.GATED:
        args = ['--', case]
    elif case == 'slash':
        args = ['--', 'relative/validate']
    elif case == 'missing':
        args = ['--', 'does-not-exist']
    elif case == 'separator':
        args = [str(tool)]
    elif case == 'empty':
        args = ['--']
    elif case == 'bad-deadline':
        args = [SlotAlways.DEADLINE_FLAG, 'invalid', '--', str(tool)]
    elif case in ('deadline', 'late-grant', 'late-grant-settle-fails'):
        args = [SlotAlways.DEADLINE_FLAG, '5', *args]

    granted, blocked = [], []
    real_unlock = world.files.unlock

    def grant():
        paths = [p for p in world.files.glob(world.q, '*.json') if p.stem != 'outer']
        path, = paths
        row = world.read(path.stem)
        assert row['state'] == 'queued'
        granted.append(ports.clock.now())
        world.write(path, row | {'state': 'running', 'started': ports.clock.now()})
        if case == 'late-grant-settle-fails':
            ports.env['CODETEAM_BUILDQ_LOCK_WAIT'] = '0.1'
            def unlock_then_hold(token):
                real_unlock(token)
                if not blocked:
                    blocked.append(world.files.lock(world.q / '.lock'))
            monkeypatch.setattr(world.files, 'unlock', unlock_then_hold)

    if not refused and case not in ('fault', 'deadline', 'inherit', 'fallback-ticket'):
        ports.clock.call_later(5 if case in ('late-grant', 'late-grant-settle-fails') else 0.5, grant)
    status = run_always(ports, ForwardSignals(ports), args)
    paths = world.files.glob(world.q, '*.json')
    own = [p for p in paths if p.stem != 'outer']
    if refused:
        assert status == SlotAlways.REFUSED and len(reports) == 1 and len(reports[0].splitlines()) == 1 and reports[0].startswith(SlotAlways.PREFIX)
        assert not calls and not own
        return
    if case == 'late-grant-settle-fails':
        assert status == SlotAlways.DEADLINE
        assert len(reports) == 1 and len(reports[0].splitlines()) == 1 and reports[0].startswith(SlotAlways.PREFIX)
        assert not calls and len(granted) == 1 and len(blocked) == 1
        path, = own
        row = world.read(path.stem)
        assert paths == [path] and row['state'] == 'running' and granted[0] - row['submitted'] >= 5
        monkeypatch.setattr(world.files, 'unlock', real_unlock)
        real_unlock(blocked[0])
        ports.proc.processes[ports.pid].ends = ports.clock.monotonic()
        assert not ports.proc.pid_alive(ports.pid)
        runner.tick()
        row = world.read(path.stem)
        assert (row['state'], row['exit'], row['exit_reason']) == ('done', 'unknown', SLOT_GONE)
        assert not calls and world.files.glob(world.q, '*.json') == [path]
        return
    if case in ('fault', 'deadline', 'late-grant', 'fallback-ticket'):
        deadline = case in ('deadline', 'late-grant')
        assert status == (SlotAlways.DEADLINE if deadline else SlotAlways.QUEUE_FAULT)
        assert len(reports) == 1 and len(reports[0].splitlines()) == 1 and reports[0].startswith(SlotAlways.PREFIX)
        if not deadline:
            assert 'did not start' in reports[0]
        assert not calls
        path, = own
        row = world.read(path.stem)
        assert row['state'] == 'broken'
        assert row['reason'].startswith('withdrawn: ' if deadline else 'queue fault: ')
        if case == 'late-grant':
            assert len(granted) == 1 and granted[0] - row['submitted'] >= 5
            assert 'late grant' in row['reason']
        if case == 'fallback-ticket':
            assert world.read('outer') == old
        return
    if case == 'stopped-after-start':
        assert status == SlotAlways.QUEUE_FAULT
        assert len(reports) == 1 and len(reports[0].splitlines()) == 1 and reports[0].startswith(SlotAlways.PREFIX)
        assert 'started' in reports[0] and 'retry' in reports[0]
        assert len(calls) == 1
        path, = own
        row = world.read(path.stem)
        assert (row['state'], row['exit']) == ('done', 'unknown')
        return
    assert status == child_exit and reports == []
    assert len(calls) == 1 and list(calls[0].argv) == [str(tool), 'check']
    assert calls[0].env[TicketEnv.HELD] == '1'
    if case == 'inherit':
        assert not own and world.read('outer') == old
        assert calls[0].env[TicketEnv.TICKET] == 'outer'
        return
    path, = own
    row = world.read(path.stem)
    assert row[SlotAlways.JOB_FLAG] is True and row['command'] == args[1:]
    assert calls[0].env[TicketEnv.TICKET] == row['ticket'] == path.stem
    assert (row['state'], row['exit']) == ('done', child_exit)
    assert row['started'] - row['submitted'] == pytest.approx(0.5)
    assert row['finished'] - row['started'] == pytest.approx(3)
    if case == 'twin':
        assert world.read('outer') == old
