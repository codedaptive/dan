# codechi:test zut
from pathlib import Path

import pytest

from dan.paths.creator_inbox import creator_inbox
from dan.paths.mail_hosts import mail_hosts
from dan.paths.mail_outbox import mail_outbox
from dan.paths.metrics_dir import metrics_dir
from dan.paths.state_root import state_root
from dan.paths.statusline_metrics_dir import statusline_metrics_dir


@pytest.mark.parametrize('function, home, expected', [
    (state_root, Path('/home/fixture'), Path('/home/fixture/.local/state/codeteam')),
    (state_root, '/home/fixture', Path('/home/fixture/.local/state/codeteam')),
    (state_root, '', Path('.local/state/codeteam')),
    (mail_outbox, Path('/home/fixture'), Path('/home/fixture/.local/state/codeteam/mail-outbox')),
    (mail_outbox, '/home/fixture', Path('/home/fixture/.local/state/codeteam/mail-outbox')),
    (mail_outbox, '', Path('.local/state/codeteam/mail-outbox')),
    (mail_hosts, Path('/home/fixture'), Path('/home/fixture/.local/state/codeteam/hosts.json')),
    (mail_hosts, '/home/fixture', Path('/home/fixture/.local/state/codeteam/hosts.json')),
    (mail_hosts, '', Path('.local/state/codeteam/hosts.json')),
    (metrics_dir, Path('/home/fixture'), Path('/home/fixture/.local/state/codeteam/ddfactory')),
    (metrics_dir, '/home/fixture', Path('/home/fixture/.local/state/codeteam/ddfactory')),
    (metrics_dir, '', Path('.local/state/codeteam/ddfactory')),
    (statusline_metrics_dir, Path('/home/fixture'), Path('/home/fixture/.local/state/ccdan/statusline')),
    (statusline_metrics_dir, '/home/fixture', Path('/home/fixture/.local/state/ccdan/statusline')),
    (statusline_metrics_dir, '', Path('.local/state/ccdan/statusline')),
    (creator_inbox, Path('/home/fixture'), Path('/home/fixture/.local/state/ccdan/creator-inbox.log')),
    (creator_inbox, '/home/fixture', Path('/home/fixture/.local/state/ccdan/creator-inbox.log')),
    (creator_inbox, '', Path('.local/state/ccdan/creator-inbox.log')),
])
def test_state_paths(function, home, expected):
    assert function(home) == expected


@pytest.mark.parametrize('home, environ, named_user, expected', [
    ('/home/fixture', {'CLAUDE_METRICS_DIR': '/data/metrics'}, None, Path('/data/metrics')),
    ('/home/fixture', {}, None, Path('/home/fixture/.local/state/ccdan/statusline')),
    ('/home/fixture', {'CLAUDE_METRICS_DIR': ''}, None, Path('/home/fixture/.local/state/ccdan/statusline')),
    ('/home/fixture', {'CLAUDE_METRICS_DIR': '~/x'}, None, Path('/home/fixture/x')),
    (Path('/home/fixture'), {'CLAUDE_METRICS_DIR': '~/x'}, None, Path('/home/fixture/x')),
    ('/home/fixture', None, None, Path('/home/fixture/.local/state/ccdan/statusline')),
    ('/home/fixture', {'CLAUDE_METRICS_DIR': '~bob/x'}, None, Path('~bob/x')),
    ('/home/fixture', {'CLAUDE_METRICS_DIR': '~\x00bob/x'}, None, Path('~\x00bob/x')),
    pytest.param('/home/fixture', {'CLAUDE_METRICS_DIR': '~/x\x00'}, None, Path('~/x\x00'), id='nul-after-home-prefix'),
    ('/home/fixture', {'CLAUDE_METRICS_DIR': '~bob/x'},
     lambda u: '/users/bob' if u == 'bob' else None, Path('/users/bob/x')),
    ('/home/fixture', {'CLAUDE_METRICS_DIR': '~'}, None, Path('/home/fixture')),
    ('', {'CLAUDE_METRICS_DIR': '~'}, None, Path('.')),
    ('', {'CLAUDE_METRICS_DIR': '~/x'}, None, Path('x')),
])
def test_statusline_metrics_dir_environ(home, environ, named_user, expected):
    if named_user is None:
        assert statusline_metrics_dir(home, environ) == expected
    else:
        assert statusline_metrics_dir(home, environ, named_user=named_user) == expected


def test_statusline_metrics_dir_named_user_value_error():
    def named_user(user):
        assert user == 'bob'
        raise ValueError('lookup failed')

    with pytest.raises(ValueError, match='lookup failed'):
        statusline_metrics_dir('/home/fixture', {'CLAUDE_METRICS_DIR': '~bob/x'}, named_user=named_user)
