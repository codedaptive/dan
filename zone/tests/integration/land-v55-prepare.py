"""Preparation is independent for each real ccwuji folder."""
import importlib
import json
import os
import shlex
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = [
    pytest.mark.skipif(os.environ.get('CODETEAM_TEST_GROUP', 'unit') != 'integration', reason='zone integration only'),
    pytest.mark.skipif(shutil.which('ccwuji') is None, reason='ccwuji is not on PATH'),
]
cl = setup.load_entry('cl_prepare_zit')


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(('GIT_', 'CODETEAM_', 'HERDR_')):
            monkeypatch.delenv(key)
    monkeypatch.delenv('SSH_AUTH_SOCK', raising=False)
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(home / 'config'))
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('CODETEAM_QUEUE_DIR', str(tmp_path / 'queue'))
    monkeypatch.setattr(cl, 'codeteam_tm', SimpleNamespace(build_dirs=Mock(return_value=[]), exclude=Mock()))
    repo = tmp_path / 'repo'
    repo.mkdir()

    def git(*args):
        subprocess.run(['git', *args], cwd=repo, check=True, capture_output=True, text=True)

    git('init', '-q', '-b', 'main')
    git('config', 'user.name', 'Fixture')
    git('config', 'user.email', 'fixture@local')
    git('config', 'commit.gpgSign', 'false')
    (repo / 'app').mkdir()
    (repo / 'app/lock').write_text('first\n')
    git('add', '.')
    git('commit', '-qm', 'seed')
    git('branch', 'integration')
    git('branch', 'landing')
    counter = tmp_path / 'counter'
    script = tmp_path / 'prepare.sh'
    script.write_text(f'#!/bin/sh\npwd >> {shlex.quote(str(counter))}\ntouch prepared-marker\n')
    manifest = tmp_path / 'team.toml'
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        f'[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nprepare = {json.dumps("/bin/sh " + shlex.quote(str(script)))}\n'
                        'prepare_key = "app/lock"\n[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n')
    monkeypatch.setenv('CODETEAM_MANIFEST', str(manifest))
    team = cl.Team(manifest)
    team.notify = Mock()
    cl.ensure_ccwuji_repo(team)
    return SimpleNamespace(team=team, counter=counter, script=script)


def git_dir(tree):
    return Path(setup.git_out(tree, 'rev-parse', '--path-format=absolute', '--git-dir'))


def test_prepare_reuse_change_and_request_workspace(sandbox):
    team = sandbox.team
    zone = team.root / 'zwt/app'
    request = team.root / 'wo/app/w'
    cl.ensure_zone_folder(team, 'app')
    assert sandbox.counter.is_file()
    assert sandbox.counter.read_text().splitlines() == [str(zone)]
    assert (zone / 'prepared-marker').is_file()
    assert (git_dir(zone) / 'codeteam-prepared').is_file()
    cl.ensure_zone_folder(team, 'app')
    assert sandbox.counter.read_text().splitlines() == [str(zone)]
    (zone / 'app/lock').write_text('second\n')
    cl.ensure_zone_folder(team, 'app')
    assert sandbox.counter.read_text().splitlines() == [str(zone), str(zone)]
    cl.wo_cut_folder(team, 'app', 'w', None)
    assert sandbox.counter.read_text().splitlines() == [str(zone), str(zone), str(request)]
    assert (request / 'prepared-marker').is_file()
    assert (git_dir(request) / 'codeteam-prepared').is_file()


def test_wo_cut_waits_for_folders_lock(sandbox, tmp_path, capsys):
    team = sandbox.team
    cl.ensure_zone_folder(team, 'app')
    capsys.readouterr()
    marker = tmp_path / 'holder'
    marker.write_text(f'pid={os.getpid()}\nhost={socket.gethostname()}\nkey=test\nsince={int(time.time())}\n')
    lock = team.repo / '.git/wuji/locks/folders.lock'
    os.link(marker, lock)
    timer = threading.Timer(3, lock.unlink)
    timer.start()
    try:
        folder = cl.wo_cut_folder(team, 'app', 'w', None)
    finally:
        timer.join()
        lock.unlink(missing_ok=True)
    lines = [line for line in capsys.readouterr().err.splitlines() if 'waiting for ccwuji\'s lock:' in line]
    assert len(lines) == 1 and lines[0].startswith(('wo-cut w:', 'zone folder app:')) and 'folders.lock' in lines[0]
    assert folder == team.root / 'wo/app/w'
    assert (folder / 'app/lock').read_text() == 'first\n'


def test_failure_refuses_cut_with_output_tail(sandbox, capsys):
    team = sandbox.team
    cl.ensure_zone_folder(team, 'app')
    sandbox.script.write_text('#!/bin/sh\necho prepare-output-tail\nexit 1\n')
    with pytest.raises(SystemExit) as exc:
        cl.wo_cut_folder(team, 'app', 'bad', None)
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert 'prepare failed in' in err
    assert 'prepare-output-tail' in err
    assert team.wo_file('bad').is_file()


if __name__ == '__main__':
    raise SystemExit(pytest.main([__file__, '-q']))
