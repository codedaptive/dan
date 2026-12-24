# codechi:test zut
import pytest

from dan.model.team import Session
from loop_support import tab_runtime


@pytest.fixture
def runtime():
    return tab_runtime()


@pytest.mark.parametrize('key,kind,assistant,manifest,expected', [
    pytest.param('Director', 'staff', {'agent': 'director'}, {}, 'Leads', id='director'),
    pytest.param('Designer-Moot', 'staff', {'role': 'DeSiGnEr'}, {}, 'Leads', id='designer'),
    pytest.param('orc', 'staff', {}, {}, 'Orc', id='orchestrator'),
    pytest.param('Backporter', 'staff', {'role': 'BaCkPoRtEr'}, {}, 'Orc', id='backporter-role'),
    pytest.param('Backporter', 'staff', {}, {}, 'Staff', id='backporter-name-only'),
    pytest.param('Nagatha', 'staff', {}, {'seats': {'lander': 'Nagatha'}}, 'Staff', id='lander'),
    pytest.param('Kong', 'staff', {'agent': 'spec-guard'}, {}, 'Staff', id='guard'),
    pytest.param('Perkins', 'staff', {'agent': 'security-reviewer'}, {}, 'Staff', id='security-reviewer'),
    pytest.param('docs', 'staff', {}, {}, 'Staff', id='docs'),
    pytest.param('docs-review', 'staff', {}, {}, 'Staff', id='docs-review'),
    pytest.param('NeuronKit', 'lane', {}, {}, 'NeuronKit', id='lane'),
])
def test_tab_of(runtime, key, kind, assistant, manifest, expected):
    runtime.team.data.manifest = manifest
    runtime.team.data.assistants[key] = assistant
    session = Session(key, 'Orc-Moot' if key == 'orc' else key, kind, key, runtime.team.data.root)
    if key != 'orc':
        runtime.team.seats.append(session)
    assert runtime.tab_of(session) == expected


@pytest.mark.parametrize('first_tab,orc,expected', [
    pytest.param(None, True, 'Orc', id='new'),
    pytest.param('orc', True, 'Orc', id='existing-orc'),
    pytest.param('', True, 'Orc', id='existing-unnamed'),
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
