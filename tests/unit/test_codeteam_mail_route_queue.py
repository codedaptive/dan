# codechi:test zut
import json
import time
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.team.mail_route import MailRoute, queued_for, remote_command


@pytest.mark.parametrize('entry, expected', [
    pytest.param(
        {'program': 'devlop/team-ccdan/design/ccdan/v2/bin/codeteam2',
         'args': ['say', {'home': 'devlop/team-moot/team/manifest/moot.toml'}, 'hello there']},
        'cd ~ && CODETEAM_MAIL_FORWARDED=1 PATH=/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:$PATH '
        '"$HOME"/devlop/team-ccdan/design/ccdan/v2/bin/codeteam2 say '
        '"$HOME"/devlop/team-moot/team/manifest/moot.toml \'hello there\'',
        id='plain-program',
    ),
    pytest.param(
        {'program': 'tools/my ct/v2/bin/codeteam2',
         'args': ['say', {'home': 'team files/manifest.toml'}, 'hello there']},
        'cd ~ && CODETEAM_MAIL_FORWARDED=1 PATH=/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:$PATH '
        '"$HOME"/\'tools/my ct/v2/bin/codeteam2\' say '
        '"$HOME"/\'team files/manifest.toml\' \'hello there\'',
        id='program-with-space',
    ),
])
def test_remote_command(entry, expected):
    assert remote_command(entry) == expected


@pytest.mark.parametrize("text, expected", [
    ("2026-12-21 10:04 | queued for omega | general creator NOTE Orc-Moot hi", "queued for omega"),
    ("first line\n2026-12-21 10:04 | queued for omega | general creator NOTE Orc-Moot hi\nlast line", "queued for omega"),
    ("2026-12-21 10:04 | #12 | creator | NOTE Orc-Moot | hi", None),
    ("2026-12-21 10:04 | #12 | creator | NOTE Orc-Moot | queued for omega", None),
    ("", None),
])
def test_queued_for(text, expected):
    assert queued_for(text) == expected


def _mail_route():
    home = Path('/Users/x')
    clock = FakeClock(now=1.0)
    files = FakeFiles(clock=clock)
    files.ensure_folder(home / '.local/state/codeteam')
    files.write(home / '.local/state/codeteam/hosts.json', json.dumps({
        'machines': {'mac': {'local_name': 'alpha'}, 'omega': {'local_name': 'omega'}},
        'teams': {'moot': 'omega'},
    }))
    emitted = []
    route = MailRoute(files, clock, str(home), str(home), 'alpha', 42, {}, emitted.append)
    manifest = str(home / 'devlop/team-moot/team/manifest/moot.toml')
    args = ['say', manifest, 'general', 'creator', 'NOTE', 'Orc-Moot', 'hi']
    return route, files, home / '.local/state/codeteam/mail-outbox', manifest, args


@pytest.mark.parametrize('path, target, expected', [
    pytest.param('/alias/devlop/x.toml', None, 'devlop/x.toml', id='home-link'),
    pytest.param('/alias/devlop/codeteam2', '/opt/tools/codeteam2', 'devlop/codeteam2', id='file-link-outside-home'),
])
def test_home_relative_through_a_link_to_home(path, target, expected):
    route, files, _, _, _ = _mail_route()
    files.symlink('/alias', route.home)
    if target is not None:
        files.ensure_folder(Path(route.home) / 'devlop')
        files.symlink(Path(route.home) / 'devlop/codeteam2', target)
    assert route.home_relative(path) == expected


@pytest.mark.parametrize('env, old_hosts, expected', [
    pytest.param({'CODETEAM_MAIL_FORWARDED': '1'}, False, None, id='forwarded'),
    pytest.param({'CCDAN_MAIL_FORWARDED': '1'}, False, 'omega', id='ccdan-key-ignored'),
    pytest.param({}, True, None, id='old-hosts-file-unread'),
])
def test_destination(env, old_hosts, expected):
    route, files, _, manifest, _ = _mail_route()
    route.env = env
    hosts = Path('/Users/x/.local/state/codeteam/hosts.json')
    old = Path('/Users/x/devlop/.codeteam-hosts.json')
    if old_hosts:
        files.ensure_folder(old.parent)
        files.write(old, files.read_text(hosts))
        files.remove(hosts)
    assert route.destination(manifest) == expected
    assert files.exists(old) == old_hosts


@pytest.mark.parametrize('env, expected', [
    pytest.param({'X_CODETEAM_MAIL_FORWARDED': '1'}, None, id='named-key-read'),
    pytest.param({'CODETEAM_MAIL_FORWARDED': '1'}, 'omega', id='literal-key-unread'),
])
def test_forwarded_name(monkeypatch, env, expected):
    monkeypatch.setattr('dan.team.mail_route.env_name', lambda key: f'X_{key}')
    route, _, _, manifest, _ = _mail_route()
    route.env = env
    assert route.destination(manifest) == expected
    assert remote_command({'program': 'p', 'args': []}).startswith('cd ~ && X_CODETEAM_MAIL_FORWARDED=1 ')


_LINK_CASES = [
    pytest.param({'channel': 'general', 'sender': 'Orc-Moot', 'kind': 'NOTE',
                  'to': 'creator', 'text': 'hi'}, id='with-link'),
    pytest.param(None, id='without-link'),
]


@pytest.fixture
def utc_timezone(monkeypatch):
    with monkeypatch.context() as context:
        context.setenv('TZ', 'UTC')
        time.tzset()
        yield
    time.tzset()


@pytest.mark.parametrize('link, old_entry', [
    pytest.param(*_LINK_CASES[0].values, None, id='with-link'),
    pytest.param(None, None, id='without-link'),
    pytest.param(None, '1-1.json', id='old-outbox-unread'),
])
def test_queue(link, old_entry, utc_timezone):
    route, files, outbox, _, args = _mail_route()
    old = Path('/Users/x/devlop/.codeteam-mail-outbox')
    if old_entry:
        files.ensure_folder(old)
        files.write(old / old_entry, '{}')
    program = '/Users/x/devlop/team-ccdan/design/ccdan/v2/bin/codeteam2'
    if link is None:
        route.queue('omega', program, args)
    else:
        route.queue('omega', program, args, link=link)
    assert files.is_dir(outbox)
    assert files.list_folder(outbox) == ['1000000000-42.json']
    entry = json.loads(files.read_text(outbox / '1000000000-42.json'))
    expected = {
        'to': 'omega',
        'program': 'devlop/team-ccdan/design/ccdan/v2/bin/codeteam2',
        'args': ['say', {'home': 'devlop/team-moot/team/manifest/moot.toml'},
                 'general', 'creator', 'NOTE', 'Orc-Moot', 'hi'],
        'queued': '1970-01-01T00:00:01',
    }
    if link is not None:
        expected['link'] = {'channel': 'general', 'sender': 'Orc-Moot', 'kind': 'NOTE',
                            'to': 'creator', 'text': 'hi'}
    assert entry == expected
    if old_entry:
        assert files.list_folder(old) == [old_entry]


@pytest.mark.parametrize('program, cwd', [
    pytest.param('/opt/tools/codeteam2', None, id='outside-home'),
    pytest.param('/Users/x', None, id='home-itself'),
    pytest.param('codeteam2', '/tmp/work', id='bare-name-cwd-outside-home'),
    pytest.param('v2/bin/codeteam2', None, id='relative-name-cwd-under-home'),
])
def test_queue_refuses_program(program, cwd):
    route, files, outbox, _, args = _mail_route()
    if cwd is not None:
        route.cwd = cwd
    with pytest.raises(SystemExit) as excinfo:
        route.queue('omega', program, args)
    assert program in str(excinfo.value)
    assert '\n' not in str(excinfo.value)
    assert '\r' not in str(excinfo.value)
    assert not files.is_dir(outbox) or not any(name.endswith('.json') for name in files.list_folder(outbox))


@pytest.mark.parametrize('link', _LINK_CASES)
def test_route_away(link):
    route, files, outbox, manifest, args = _mail_route()
    program = '/Users/x/devlop/team-ccdan/design/ccdan/v2/bin/codeteam2'
    if link is None:
        result = route.route_away(manifest, program, args)
    else:
        result = route.route_away(manifest, program, args, link=link)
    assert result is True
    assert files.is_dir(outbox)
    assert files.list_folder(outbox) == ['1000000000-42.json']
    entry = json.loads(files.read_text(outbox / '1000000000-42.json'))
    assert set(entry) == ({'to', 'program', 'args', 'queued'} if link is None
                          else {'to', 'program', 'args', 'queued', 'link'})
    assert entry['program'] == 'devlop/team-ccdan/design/ccdan/v2/bin/codeteam2'
    if link is not None:
        assert entry['link'] == link
