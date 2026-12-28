# codechi:test zut
from pathlib import Path

import pytest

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
])
def test_state_paths(function, home, expected):
    assert function(home) == expected


@pytest.mark.parametrize('home, environ, expected', [
    ('/home/fixture', {'CLAUDE_METRICS_DIR': '/data/metrics'}, Path('/data/metrics')),
    ('/home/fixture', {}, Path('/home/fixture/.local/state/ccdan/statusline')),
    ('/home/fixture', {'CLAUDE_METRICS_DIR': ''}, Path('/home/fixture/.local/state/ccdan/statusline')),
    ('/home/fixture', {'CLAUDE_METRICS_DIR': '~/x'}, Path('/home/fixture/x')),
    (Path('/home/fixture'), {'CLAUDE_METRICS_DIR': '~/x'}, Path('/home/fixture/x')),
    ('/home/fixture', None, Path('/home/fixture/.local/state/ccdan/statusline')),
])
def test_statusline_metrics_dir_environ(home, environ, expected):
    assert statusline_metrics_dir(home, environ) == expected
