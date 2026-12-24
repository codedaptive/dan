# codechi:test zit
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from dan.paths.mail_hosts import mail_hosts
from dan.paths.mail_outbox import mail_outbox


@pytest.mark.parametrize('with_link', [pytest.param(True, id='with-link'), pytest.param(False, id='without-link')])
def test_forwarder_link_log(tmp_path, with_link):
    root = Path(__file__).resolve().parents[3]
    tools = tmp_path / 'tools'
    tools.mkdir()
    ssh = tools / 'ssh'
    ssh.write_text('#!/bin/sh\nprintf delivered\n')
    ssh.chmod(0o755)
    hosts = mail_hosts(tmp_path)
    hosts.parent.mkdir(parents=True)
    hosts.write_text(json.dumps({
        'machines': {'omega': {'local_name': 'omega', 'ssh': 'claude@omega'}}
    }))
    outbox = mail_outbox(tmp_path)
    outbox.mkdir()
    entry_path = outbox / '0001-1.json'
    channel = tmp_path / 'chan/link-x.log'
    entry = {
        'program': 'devlop/x/v2/bin/codeteam2',
        'to': 'omega',
        'args': ['say', {'home': 'devlop/team-x/x.toml'}, 'general', 'orc', 'NOTE', 'orc', 'hi'],
        'queued': '2026-12-22T10:00:00',
    }
    if with_link:
        entry['link'] = {'channel': str(channel), 'sender': 'assistant', 'kind': 'NOTE',
                         'to': 'orc', 'text': 'hello there'}
    entry_path.write_text(json.dumps(entry))
    env = dict(os.environ, HOME=str(tmp_path), PYTHONPATH=str(root / 'lib'),
               PATH=str(tools) + os.pathsep + os.environ.get('PATH', ''))

    result = subprocess.run([sys.executable, str(root / 'bin/codeteam-mail-forward')],
                            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert not entry_path.exists()
    if with_link:
        assert channel.exists()
        line = channel.read_text()
        assert re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d \| assistant \| NOTE orc \| hello there\n', line)
        again = subprocess.run([sys.executable, str(root / 'bin/codeteam-mail-forward')],
                               cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
        assert again.returncode == 0, again.stderr
        assert channel.read_text() == line
    else:
        assert not channel.exists()
