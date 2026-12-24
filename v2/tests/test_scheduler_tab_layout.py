# codechi:test zit
import pytest

from dan.model.team import Session
from loop_support import tab_runtime


@pytest.fixture
def runtime():
    return tab_runtime()


@pytest.mark.parametrize('omitted,expected', [
    pytest.param(set(), {
        'Leads': {'Director', 'Designer'},
        'Orc': {'orc', 'Backporter'},
        'Staff': {'Kong', 'Nagatha', 'Perkins', 'docs', 'docs-review'},
        'Team': {'Moot-codeteam2'},
        'NeuronKit': {'NeuronKit'},
    }, id='full-team'),
    pytest.param({'Backporter', 'Perkins'}, {
        'Leads': {'Director', 'Designer'},
        'Orc': {'orc'},
        'Staff': {'Kong', 'Nagatha', 'docs', 'docs-review'},
        'Team': {'Moot-codeteam2'},
        'NeuronKit': {'NeuronKit'},
    }, id='without-backporter-or-perkins'),
])
def test_team_layout(runtime, omitted, expected):
    runtime.team.data.manifest = {'seats': {'lander': 'Nagatha'}}
    runtime.team.data.assistants = {
        'Director': {'agent': 'director'},
        'Designer-Moot': {'role': 'designer'},
        'Backporter': {'role': 'backporter'},
        'Kong': {'agent': 'spec-guard'},
        'Nagatha': {},
        'Perkins': {'agent': 'security-reviewer'},
        'docs': {'agent': 'docs'},
        'docs-review': {'agent': 'docs-review'},
    }
    for key, agent, kind in [
        ('Director', 'Director', 'staff'), ('Designer-Moot', 'Designer', 'staff'),
        ('Backporter', 'Backporter', 'staff'), ('Kong', 'Kong', 'staff'),
        ('Nagatha', 'Nagatha', 'staff'), ('Perkins', 'Perkins', 'staff'),
        ('docs', 'docs', 'staff'), ('docs-review', 'docs-review', 'staff'),
        ('NeuronKit', 'NeuronKit', 'lane'),
    ]:
        if key not in omitted:
            runtime.team.seats.append(Session(key, key, kind, agent, runtime.team.data.root))
    ws = runtime.workspace()
    for seat in runtime.team.sessions():
        runtime.ensure_pane(seat, ws)
    runtime.ensure_daemon_pane(ws)
    panes = runtime.herdr.panes(ws)
    assert {tab['label']: {pane['label'] for pane in panes if pane['tab_id'] == tab['tab_id']}
            for tab in runtime.herdr.tabs(ws)} == expected
