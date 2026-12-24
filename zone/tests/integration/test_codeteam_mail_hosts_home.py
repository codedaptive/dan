# codechi:test zit
import json

import pytest

from dan.adapters.files import LocalFiles
from dan.fakes.clock import FakeClock
from dan.team.mail_route import MailRoute


@pytest.mark.parametrize('old_team, new_team', [
    pytest.param('omega', None, id='old-adopted'),
    pytest.param(None, 'omega', id='new-only'),
    pytest.param('mac', 'omega', id='both-present'),
])
def test_destination(tmp_path, old_team, new_team):
    old = tmp_path / 'devlop/.codeteam-hosts.json'
    new = tmp_path / '.local/state/codeteam/hosts.json'
    machines = {'mac': {'local_name': 'alpha'}, 'omega': {'local_name': 'omega'}}
    if old_team is not None:
        old.parent.mkdir(parents=True)
        old.write_text(json.dumps({'machines': machines, 'teams': {'moot': old_team}}))
    if new_team is not None:
        new.parent.mkdir(parents=True)
        new.write_text(json.dumps({'machines': machines, 'teams': {'moot': new_team}}))
    expected = json.dumps({'machines': machines, 'teams': {'moot': 'omega'}})
    emitted = []
    route = MailRoute(LocalFiles(), FakeClock(now=1.0), str(tmp_path), str(tmp_path),
                      'alpha', 42, {}, emitted.append)
    manifest = str(tmp_path / 'devlop/team-moot/team/manifest/moot.toml')
    assert route.destination(manifest) == 'omega'
    assert new.exists()
    assert new.read_text() == expected
    if old_team is not None and new_team is not None:
        assert old.exists()
        assert old.read_text() == json.dumps({'machines': machines, 'teams': {'moot': 'mac'}})
    elif old_team is not None:
        assert not old.exists()
        assert list((tmp_path / 'devlop').iterdir()) == []
    else:
        assert not old.exists()
        assert not (tmp_path / 'devlop').exists()
