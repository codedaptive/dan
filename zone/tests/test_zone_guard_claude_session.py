# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.hooks.session import Session
from dan.hooks.zone_guard.main import main
from dan.testing.hooks import hook_inputs


class _SessionFiles(FakeFiles):
    def __init__(self, *, unreadable=False, fail_write=False):
        super().__init__(clock=FakeClock())
        self.unreadable = unreadable
        self.fail_write = fail_write

    def read_manifest(self, path, *, binary=False):
        if self.unreadable and Path(path) == Path('/config/team.toml'):
            raise OSError('injected manifest read fault')
        return super().read_manifest(path, binary=binary)

    def write_atomic(self, path, data, **kwargs):
        if self.fail_write and Path(path).name == '.session.json':
            raise OSError('injected session write fault')
        return super().write_atomic(path, data, **kwargs)


@pytest.mark.parametrize('case', [
    'lane-startup', 'staff-resume', 'lane-compact', 'lane-clear', 'staff-override-claude',
    'missing-start-id', 'empty-start-id', 'missing-session-id', 'empty-session-id',
    'wrong-session-id', 'missing-transcript', 'empty-transcript', 'wrong-transcript',
    'unsupported-source', 'unknown-seat', 'missing-manifest', 'broken-manifest',
    'unreadable-manifest', 'empty-manifest', 'invalid-harness', 'codex-inherited',
    'codex-override', 'codex-no-session', 'non-session-start', 'atomic-write-fault',
])
def test_claude_session_start(case):
    lane = case in ('lane-startup', 'lane-compact', 'lane-clear')
    seat = 'alpha' if lane else 'beta'
    source = 'clear' if case == 'lane-clear' else ('compact' if case in ('lane-compact', 'atomic-write-fault') else (
        'resume' if case == 'staff-resume' else 'startup'))
    files = _SessionFiles(unreadable=case == 'unreadable-manifest', fail_write=case == 'atomic-write-fault')
    env = {'CODETEAM_SESSION': 'Alpha' if lane else seat, 'CODETEAM_MANIFEST': '/config/team.toml',
           'CODETEAM_START_ID': 'launch-current', 'CODETEAM_RUNTIME': 'herdr',
           'CODETEAM_BIN': '/opt/dan/v2/bin/codeteam2'}
    if lane:
        env['CODETEAM_SWT'] = '/team-x/workcrews/alpha/repo'
    payload = {'hook_event_name': 'SessionStart', 'source': source, 'session_id': 'session-current',
               'transcript_path': '/transcripts/current.jsonl', 'start_id': 'payload-not-authority'}
    if case == 'missing-start-id':
        del env['CODETEAM_START_ID']
    elif case == 'empty-start-id':
        env['CODETEAM_START_ID'] = ''
    elif case == 'missing-session-id':
        del payload['session_id']
    elif case == 'empty-session-id':
        payload['session_id'] = ''
    elif case == 'wrong-session-id':
        payload['session_id'] = 42
    elif case == 'missing-transcript':
        del payload['transcript_path']
    elif case == 'empty-transcript':
        payload['transcript_path'] = ''
    elif case == 'wrong-transcript':
        payload['transcript_path'] = ['not', 'a', 'path']
    elif case == 'unsupported-source':
        payload['source'] = 'other'
    elif case == 'unknown-seat':
        env['CODETEAM_SESSION'] = 'unknown'
    elif case == 'non-session-start':
        payload['hook_event_name'] = 'PreToolUse'

    team_harness = 'codex' if case in ('codex-inherited', 'codex-no-session', 'staff-override-claude') else (
        'invalid' if case == 'invalid-harness' else 'claude')
    manifest = (f'harness = "{team_harness}"\n[[lanes]]\nname = "alpha"\n'
                '[[assistants]]\nname = "beta"\n')
    if case == 'codex-override':
        manifest += 'harness = "codex"\n'
    elif case == 'staff-override-claude':
        manifest += 'harness = "claude"\n'
    if case == 'empty-manifest':
        manifest = ''
    elif case == 'broken-manifest':
        manifest = 'harness = ['
    files.ensure_folder('/config')
    if case != 'missing-manifest':
        files.write('/config/team.toml', manifest)
    previous = {'start_id': 'launch-old', 'session_id': 'session-old',
                'transcript_path': '/transcripts/old.jsonl', 'source': 'startup'}
    thread = {'harness': 'codex', 'thread_id': 'thread-old', 'start_id': 'launch-old', 'source': 'resume'}
    for name in ('alpha', 'beta'):
        home = Path('/seats') / name
        files.ensure_folder(home)
        if name != seat or case not in ('lane-startup', 'codex-no-session'):
            record = previous | {'start_id': 'launch-current'} if case == 'lane-clear' and name == seat else previous
            files.write(home / '.session.json', json.dumps(record))
        files.write(home / '.thread.json', json.dumps(thread))
    inputs = hook_inputs(env, json.dumps(payload), files=files, seats=[
        {'key': 'alpha', 'display': 'Alpha', 'home': '/seats/alpha'},
        {'key': 'beta', 'display': 'Beta', 'home': '/seats/beta'},
    ])
    ctx = Session(**inputs)
    main(ctx, 'start')
    target = Path('/seats') / seat / '.session.json'
    if case in ('lane-startup', 'staff-resume', 'lane-compact', 'lane-clear', 'staff-override-claude'):
        assert files.exists(target)
        assert json.loads(files.read_text(target)) == {
            'start_id': 'launch-current', 'session_id': 'session-current',
            'transcript_path': '/transcripts/current.jsonl', 'source': source,
        }
    elif case == 'codex-no-session':
        assert not files.exists(target)
    else:
        assert json.loads(files.read_text(target)) == previous
    other = 'beta' if seat == 'alpha' else 'alpha'
    assert json.loads(files.read_text(Path('/seats') / other / '.session.json')) == previous
    for name in ('alpha', 'beta'):
        assert json.loads(files.read_text(Path('/seats') / name / '.thread.json')) == thread
    if case == 'atomic-write-fault':
        diagnostic = inputs['stdout'].getvalue() + inputs['stderr'].getvalue()
        if files.exists(ctx.LOG):
            diagnostic += files.read_text(ctx.LOG)
        assert 'injected session write fault' in diagnostic
        assert '/opt/dan/v2/bin/codeteam2 handoff /config/team.toml --read' in inputs['stdout'].getvalue()
