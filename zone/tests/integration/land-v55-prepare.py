"""Preparation is independent for each real jj workspace."""
import importlib.machinery
import importlib.util
import json
import os
import shlex
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
JJ = Path('/opt/homebrew/bin/jj')
pytestmark = [
    pytest.mark.skipif(os.environ.get('CODETEAM_TEST_GROUP', 'unit') != 'integration', reason='zone integration only'),
    pytest.mark.skipif(not JJ.is_file(), reason='jj is not installed'),
]
loader = importlib.machinery.SourceFileLoader('cl_prepare_zit', str(ROOT / 'bin/codeteam-land'))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(('GIT_', 'JJ_', 'CODETEAM_', 'HERDR_')):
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
                        f'[land]\nv55 = true\nseed_index = false\nprepare = {json.dumps("/bin/sh " + shlex.quote(str(script)))}\n'
                        'prepare_key = "app/lock"\n[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    cfg = cl.jj_config(team)
    cl.ensure_jj_repo(team, cfg)
    return SimpleNamespace(team=team, cfg=cfg, counter=counter, script=script)


def test_prepare_reuse_change_and_request_workspace(sandbox):
    team, cfg = sandbox.team, sandbox.cfg
    zone = team.root / 'zwt/app'
    request = team.root / 'wo/app/w'
    cl.ensure_zone_folder(team, 'app', cfg)
    assert sandbox.counter.is_file()
    assert sandbox.counter.read_text().splitlines() == [str(zone)]
    assert (zone / 'prepared-marker').is_file()
    assert (zone / '.jj/codeteam-prepared').is_file()
    cl.ensure_zone_folder(team, 'app', cfg)
    assert sandbox.counter.read_text().splitlines() == [str(zone)]
    (zone / 'app/lock').write_text('second\n')
    cl.ensure_zone_folder(team, 'app', cfg)
    assert sandbox.counter.read_text().splitlines() == [str(zone), str(zone)]
    cl.wo_cut_folder(team, 'app', 'w', None)
    assert sandbox.counter.read_text().splitlines() == [str(zone), str(zone), str(request)]
    assert (request / 'prepared-marker').is_file()
    assert (request / '.jj/codeteam-prepared').is_file()


def test_failure_refuses_cut_with_output_tail(sandbox, capsys):
    team = sandbox.team
    cl.ensure_zone_folder(team, 'app', sandbox.cfg)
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
