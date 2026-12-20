# codechi:test zut
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.panes import FakePanes
from dan.model.team import Session
from dan.scheduler.runtime import Runtime
from dan.team.team_session import session as team_session


@pytest.fixture
def runtime():
    root = Path('/team')
    rt = Runtime.__new__(Runtime)
    seats = [Session('orc', 'Orc-Moot', 'staff', 'orc', root)]
    rt.team = SimpleNamespace(
        product='Moot',
        data=SimpleNamespace(
            root=root,
            manifest={},
            assistants={'Director': {'agent': 'director'}, 'Designer-Moot': {'role': 'designer'},
                        'Kong': {'role': 'guard'}, 'Nagatha': {}},
        ),
        seats=seats,
        sessions=lambda: seats,
    )
    rt.team.session = partial(team_session, rt.team)
    rt.herdr = FakePanes(FakeClock())
    return rt


@pytest.mark.parametrize('key,display,agent,kind,manifest,orc,expected', [
    pytest.param('Director', 'Director', 'Director', 'staff', {}, True, 'direct', id='director'),
    pytest.param('Designer-Moot', 'Designer-Moot', 'Designer-Moot', 'staff', {}, True, 'direct', id='designer'),
    pytest.param('orc', 'Orc-Moot', 'orc', 'staff', {}, True, 'Orc-Moot', id='orchestrator'),
    pytest.param('Nagatha', 'Nagatha', 'Nagatha', 'staff', {'seats': {'lander': 'Nagatha'}}, True, 'Orc-Moot',
                 id='seats-lander'),
    pytest.param('nag', 'Nagatha', 'moot-nag', 'staff', {'seats': {'lander': 'nagatha'}}, True, 'Orc-Moot',
                 id='lander-by-display'),
    pytest.param('nag', 'Nag', 'Nagatha', 'staff', {'seats': {'lander': 'Nagatha'}}, True, 'Orc-Moot',
                 id='lander-by-agent'),
    pytest.param('Nagatha', 'Nagatha', 'Nagatha', 'staff', {'seats': {'lander': 'Nagatha'}}, False, 'staff',
                 id='lander-no-orc'),
    pytest.param('Nagatha', 'Nagatha', 'Nagatha', 'staff', {'builder': 'Nagatha'}, True, 'staff',
                 id='builder-not-lander'),
    pytest.param('Lander', 'Lander', 'Lander', 'staff', {}, True, 'Orc-Moot', id='default-lander'),
    pytest.param('Kong', 'Kong', 'Kong', 'staff', {}, True, 'staff', id='guard'),
    pytest.param('Nagatha', 'Nagatha', 'Nagatha', 'staff', {}, True, 'staff', id='other-staff'),
    pytest.param('NeuronKit', 'NeuronKit', 'NeuronKit', 'lane', {}, True, 'NeuronKit', id='lane'),
])
def test_tab_of(runtime, key, display, agent, kind, manifest, orc, expected):
    runtime.team.data.manifest = manifest
    session = Session(key, display, kind, agent, runtime.team.data.root)
    if not orc:
        runtime.team.seats.clear()
    if key != 'orc':
        runtime.team.seats.append(session)
    assert runtime.tab_of(session) == expected


@pytest.mark.parametrize('first_tab,orc,expected', [
    pytest.param(None, True, 'Orc-Moot', id='new'),
    pytest.param('orc', True, 'Orc-Moot', id='existing-orc'),
    pytest.param('', True, 'Orc-Moot', id='existing-unnamed'),
    pytest.param('orc', False, 'orc', id='no-orc-session'),
])
def test_workspace(runtime, first_tab, orc, expected):
    if not orc:
        runtime.team.seats.clear()
    if first_tab is not None:
        created = runtime.herdr.workspace_create(str(runtime.team.data.root), runtime.team.product)
        runtime.herdr.tab_rename(created['tab']['tab_id'], first_tab)
    tabs = runtime.herdr.tabs(runtime.workspace())
    assert tabs[0]['label'] == expected
    assert len(tabs) == 1
