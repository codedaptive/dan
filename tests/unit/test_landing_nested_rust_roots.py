from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.landing.landing import checks, roots, step_folders
from landing_cases import memory


@pytest.fixture
def nested_case():
    ports = memory()
    tree = Path('/tree')
    ports.git_index.init(str(tree))
    for name in ('crates/atlas/Cargo.toml', 'crates/atlas/src/lib.rs',
                 'crates/atlas/tests/api/main.rs', 'crates/atlas/tests/api/sub/helper.rs',
                 'crates/atlas/tests/other/main.rs', 'crates/atlas/tests/helpers/mod.rs', 'scripts/x/a.py'):
        path = tree / name
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, '[package]\nname = "atlas"\n' if name.endswith('Cargo.toml') else '')
    real = ports.zone_tool()
    nested = ('crates/atlas/tests/api', 'crates/atlas/src')
    helpers = 'crates/atlas/tests/helpers'
    legs = [('cargo', 'crates/atlas', ('api',))]
    ports.zone_tool = lambda: SimpleNamespace(
        root_plan=lambda path, rel, group, kinds: (legs, [], True, [])
        if any(rel == d or rel.startswith(d + '/') for d in nested) else ([], [], False, [])
        if rel == helpers or rel.startswith(helpers + '/') else real.root_plan(path, rel, group, kinds),
        plan_legs=lambda path, rel, owned, group, kinds: (legs, [], [])
        if any(rel == d or rel.startswith(d + '/') for d in nested) else ([], [], [])
        if rel == helpers or rel.startswith(helpers + '/') else real.plan_legs(path, rel, owned, group, kinds),
        real_rel=real.real_rel,
        scope_dirs=lambda path, folder, depth=None: [folder],
    )
    return ports, tree


@pytest.fixture
def root_case(nested_case):
    ports, _ = nested_case
    tree = Path('/workspace')
    ports.files.ensure_folder(tree / 'tests/api')
    ports.files.write_text(tree / 'Cargo.toml', '[package]\nname = "workspace-root"\n')
    ports.git_index.init(str(tree))
    ports.files.write_text(tree / 'tests/api/main.rs', '')
    real = ports.zone_tool()
    legs = [('cargo', '.', ('api',))]
    ports.zone_tool = lambda: SimpleNamespace(
        root_plan=lambda path, rel, group, kinds: (legs, [], True, [])
        if rel == 'tests/api' else real.root_plan(path, rel, group, kinds),
        plan_legs=lambda path, rel, owned, group, kinds: (legs, [], [])
        if rel == 'tests/api' else real.plan_legs(path, rel, owned, group, kinds),
        real_rel=real.real_rel, scope_dirs=real.scope_dirs,
    )
    return ports, tree


@pytest.mark.parametrize('case,owned,expected,token', [
    pytest.param('nested_case', ['crates/atlas/tests/api'], ['tests z (crates/atlas/tests/api)'], 'DIR=crates/atlas/tests/api', id='nested-only'),
    pytest.param('nested_case', ['crates/atlas', 'crates/atlas/tests/api'], ['tests z (crates/atlas)'], 'DIR=crates/atlas', id='crate-first'),
    pytest.param('nested_case', ['crates/atlas/tests/api', 'crates/atlas'], ['tests z (crates/atlas)'], 'DIR=crates/atlas', id='nested-first'),
    pytest.param('nested_case', ['crates/atlas/tests/helpers'], ['tests z (crates/atlas/tests/helpers)'], 'DIR=crates/atlas/tests/helpers', id='no-target'),
    pytest.param('root_case', ['tests/api'], ['tests z (tests/api)'], 'DIR=tests/api', id='workspace-root-cargo'),
])
def test_zone_tests(request, case, owned, expected, token):
    ports, tree = request.getfixturevalue(case)
    team = SimpleNamespace(m={'lanes': [{'name': 'z', 'path': '.'}], 'env': {}},
                           zones={'z': owned}, c=lambda key, default: default)
    steps = checks.zone_tests(ports, team, tree, 'z', 'post', group='unit', files=())
    assert [name for name, _ in steps] == expected
    assert f'{token} CLASS=post' in steps[0][1]


@pytest.mark.parametrize('owned,group,cfg,expected', [
    pytest.param(['crates/atlas/tests/api'], 'unit', {}, ['crates/atlas/tests/api'], id='nested-only'),
    pytest.param(['crates/atlas/tests/helpers'], 'unit', {}, ['crates/atlas/tests/helpers'], id='no-target'),
    pytest.param(['crates/atlas', 'crates/atlas/tests/helpers'], 'unit', {}, ['crates/atlas'], id='crate-covers-no-target'),
    pytest.param(['crates/atlas', 'crates/atlas/tests/api'], 'unit', {}, ['crates/atlas'], id='crate-covers-nested'),
    pytest.param(['crates/atlas/tests/api'], 'unit', {'skip_tests': ['crates/atlas']}, [], id='skip-crate-unit'),
    pytest.param(['crates/atlas/tests/api'], 'integration', {'skip_tests': ['crates/atlas']},
                 ['crates/atlas/tests/api'], id='skip-crate-integration'),
])
def test_test_folders(nested_case, owned, group, cfg, expected):
    ports, tree = nested_case
    team = SimpleNamespace(m={'lanes': [{'name': 'z', 'path': '.'}], 'env': {}},
                           zones={'z': owned}, c=lambda key, default: cfg.get(key, default))
    assert roots.test_folders(ports, team, tree, 'z', group, ()) == expected


@pytest.mark.parametrize('folder,files,expected', [
    pytest.param('crates/atlas/tests/api', ['crates/atlas/tests/api/main.rs'],
                 ['crates/atlas/tests/api'], id='nested-main'),
    pytest.param('crates/atlas/tests/api', ['crates/atlas/tests/api/sub/helper.rs'],
                 ['crates/atlas/tests/api'], id='nested-descendant'),
    pytest.param('crates', ['crates/atlas/src/lib.rs'], ['crates/atlas'], id='crate-below-owned'),
    pytest.param('crates/atlas/src', ['crates/atlas/src/lib.rs'], [], id='outside-tests'),
    pytest.param('scripts/x', ['scripts/x/a.py'], [], id='no-manifest'),
])
def test_changed_roots(nested_case, folder, files, expected):
    ports, tree = nested_case
    assert roots.changed_roots(ports, tree, folder, files) == expected


@pytest.mark.parametrize('case,selected,expected', [
    pytest.param('nested_case', ['crates/atlas/tests/api', 'crates/atlas'], ['crates/atlas'], id='nested-first'),
    pytest.param('nested_case', ['crates/atlas', 'crates/atlas/tests/api'], ['crates/atlas'], id='crate-first'),
    pytest.param('nested_case', ['crates/atlas/tests/helpers', 'crates/atlas'], ['crates/atlas'], id='no-target-first'),
    pytest.param('nested_case', ['crates/atlas/tests/api'], ['crates/atlas/tests/api'], id='nested-only'),
    pytest.param('root_case', ['tests/api'], ['tests/api'], id='workspace-root-cargo'),
])
def test_step_folders(request, case, selected, expected):
    ports, tree = request.getfixturevalue(case)
    assert step_folders.step_folders(ports, tree, selected, 'unit', False) == expected


def test_zone_tests_scans_each_nested_folder_once_per_plan():
    ports = memory()
    tree = Path('/tree')
    ports.git_index.init(str(tree))
    ports.files.write_text(tree / 'Cargo.toml', '[package]\nname = "atlas"\n')
    owned = ['tests/api', 'tests/other']
    for folder in owned:
        ports.files.ensure_folder(tree / folder / '.probe')
        ports.files.write_text(tree / folder / '.probe/helper.rs', '')
    team = SimpleNamespace(m={'lanes': [{'name': 'z', 'path': '.'}], 'env': {}},
                           zones={'z': owned}, c=lambda key, default: default)
    with patch.object(ports.files, 'list_folder', wraps=ports.files.list_folder) as lists:
        for count in (1, 2):
            steps = checks.zone_tests(ports, team, tree, 'z', 'post', group='unit', files=())
            assert [name for name, _ in steps] == ['tests z (tests/api)', 'tests z (tests/other)']
            for folder in owned:
                assert sum(call.args[0] == tree / folder / '.probe' for call in lists.call_args_list) == count
