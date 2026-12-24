# codechi:test zit
import pytest

from dan.model.errors import HerdrError
from dan.model.team import Session
from loop_support import tab_runtime


@pytest.fixture
def old_layout():
    runtime = tab_runtime()
    runtime.team.data.manifest = {'seats': {'lander': 'Nagatha'}}
    runtime.team.data.assistants = {
        'Director': {'agent': 'director'}, 'Designer-Moot': {'role': 'designer'},
        'Backporter': {'role': 'backporter'}, 'Kong': {'agent': 'spec-guard'},
        'Nagatha': {}, 'Perkins': {'agent': 'security-reviewer'},
        'docs': {'agent': 'docs'}, 'docs-review': {'agent': 'docs-review'},
    }
    root = runtime.team.data.root
    for key, agent, kind in [
        ('Director', 'Director', 'staff'), ('Designer-Moot', 'Designer', 'staff'),
        ('Backporter', 'Backporter', 'staff'), ('Kong', 'Kong', 'staff'),
        ('Nagatha', 'Nagatha', 'staff'), ('Perkins', 'Perkins', 'staff'),
        ('docs', 'docs', 'staff'), ('docs-review', 'docs-review', 'staff'),
        ('NeuronKit', 'NeuronKit', 'lane'),
    ]:
        runtime.team.seats.append(Session(key, key, kind, agent, root))
    herdr = runtime.herdr
    first = herdr.workspace_create(str(root), 'Moot')
    ws = first['workspace']['workspace_id']
    herdr.tab_rename(first['tab']['tab_id'], 'Orc-Moot')
    for tab, labels in [
        (first, ['orc', 'Nagatha']),
        (herdr.tab_create(ws, str(root), 'direct'), ['Director', 'Designer']),
        (herdr.tab_create(ws, str(root), 'staff'),
         ['Kong', 'Perkins', 'Backporter', 'docs', 'docs-review', 'Moot-codeteam2']),
        (herdr.tab_create(ws, str(root), 'NeuronKit'), ['NeuronKit']),
    ]:
        pane = tab['root_pane']['pane_id']
        herdr.pane_rename(pane, labels[0])
        for label in labels[1:]:
            herdr.pane_rename(herdr.pane_split(pane, 'right', str(root))['pane']['pane_id'], label)
    logs = []
    runtime.log = logs.append
    return runtime, ws, logs


@pytest.mark.parametrize('case', ['move', 'repeat', 'error'])
def test_regroup(old_layout, case):
    runtime, ws, logs = old_layout
    herdr = runtime.herdr
    moves = []
    move = herdr.pane_move
    if case == 'repeat':
        runtime.regroup()
    kong = next(p['pane_id'] for p in herdr.panes(ws) if p['label'] == 'Kong')

    def pane_move(pane, tab):
        moves.append((pane, tab))
        if case == 'error' and pane == kong:
            raise HerdrError('pane_not_found', pane)
        return move(pane, tab)

    herdr.pane_move = pane_move
    runtime.regroup()
    panes = herdr.panes(ws)
    layout = {tab['label']: {pane['label'] for pane in panes if pane['tab_id'] == tab['tab_id']}
              for tab in herdr.tabs(ws)}
    if case == 'error':
        assert layout == {
            'Orc': {'orc', 'Backporter'}, 'Leads': {'Director', 'Designer'},
            'Staff': {'Nagatha', 'Perkins', 'docs', 'docs-review'},
            'Team': {'Moot-codeteam2'}, 'NeuronKit': {'NeuronKit'}, 'staff': {'Kong'},
        }
        assert len(logs) == 1 and 'Kong' in logs[0]
    else:
        assert layout == {
            'Orc': {'orc', 'Backporter'}, 'Leads': {'Director', 'Designer'},
            'Staff': {'Kong', 'Nagatha', 'Perkins', 'docs', 'docs-review'},
            'Team': {'Moot-codeteam2'}, 'NeuronKit': {'NeuronKit'},
        }
        if case == 'repeat':
            assert moves == []
