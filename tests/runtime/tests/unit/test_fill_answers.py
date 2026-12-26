# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.terminal import FakeTerminal
from dan.runtime.init.branch_step import _fill_answers


@pytest.mark.parametrize('record,expected', [
    ({'exists': True}, {}),
    ({'exists': True, 'mirror_remote': 'origin'}, {}),
    ({'exists': True, 'mirror_remote': 'backup'}, {'mirror_remote': 'backup'}),
    ({'exists': True, 'mirror_remote': 'none'}, {'mirror_remote': 'none'}),
], ids=['absent', 'origin', 'private', 'off'])
def test_fill_answers(runtime_session, record, expected):
    team = SimpleNamespace(manifest=Path('/team/manifest.toml'), m={})
    files = runtime_session.ports.files
    files.ensure_folder(team.manifest.parent)
    files.write_text(team.manifest, '')
    branches = {'candidate': 'candidate', 'main': 'main'}
    _fill_answers(runtime_session, team, {'branches': branches, **record})
    assert team.m == {'branches': branches, **expected}


@pytest.mark.parametrize('answers,record,manifest,initial,expected,prompts,tty,said', [
    ('c2\nm2\nbackup2', {'exists': True, 'mirror_remote': 'backup'}, '', {},
     {'branches': {'candidate': 'c2', 'main': 'm2'}, 'mirror_remote': 'backup2'},
     {'candidate': 'cand', 'main': 'main', 'mirror_remote': 'backup'}, True, None),
    ('\n\n\n', {'exists': True, 'mirror_remote': 'backup'}, '', {},
     {'branches': {'candidate': 'cand', 'main': 'main'}, 'mirror_remote': 'backup'},
     {'candidate': 'cand', 'main': 'main', 'mirror_remote': 'backup'}, True, None),
    ('\n\n-', {'exists': True, 'mirror_remote': 'backup'}, '', {},
     {'branches': {'candidate': 'cand', 'main': 'main'}, 'mirror_remote': 'none'},
     {'candidate': 'cand', 'main': 'main', 'mirror_remote': 'backup'}, True, None),
    ('\n\nnone', {'exists': True, 'mirror_remote': 'backup'}, '', {},
     {'branches': {'candidate': 'cand', 'main': 'main'}, 'mirror_remote': 'none'},
     {'candidate': 'cand', 'main': 'main', 'mirror_remote': 'backup'}, True, None),
    ('c2\nm2\norigin', {'exists': True, 'mirror_remote': 'backup'}, '', {},
     {'branches': {'candidate': 'c2', 'main': 'm2'}},
     {'candidate': 'cand', 'main': 'main', 'mirror_remote': 'backup'}, True, None),
    ('\n\n\n', {'exists': True}, '', {},
     {'branches': {'candidate': 'cand', 'main': 'main'}},
     {'candidate': 'cand', 'main': 'main', 'mirror_remote': 'private mirror'}, True, None),
    ('m2', {'exists': True, 'mirror_remote': 'backup'},
     'mirror_remote = "keep-remote"\n\n[branches]\ncandidate = "keep"\n',
     {'branches': {'candidate': 'keep'}, 'mirror_remote': 'keep-remote'},
     {'branches': {'candidate': 'keep', 'main': 'm2'}, 'mirror_remote': 'keep-remote'},
     {'main': 'main'}, True, None),
    ('ignored\nignored\nignored', {'exists': False, 'mirror_remote': 'backup'}, '', {},
     {'branches': {'candidate': 'cand', 'main': 'main'}, 'mirror_remote': 'backup'}, {}, True, None),
    ('ignored\nignored\nignored', {'exists': True}, '', {},
     {'branches': {'candidate': 'cand', 'main': 'main'}}, {}, False, '  mirror_remote = private mirror'),
    ('ignored', {'exists': True, 'mirror_remote': 'backup'},
     'mirror_remote = "keep-remote"\n\n[branches]\ncandidate = "keep"\nmain = ""\n',
     {'branches': {'candidate': 'keep', 'main': ''}, 'mirror_remote': 'keep-remote'},
     {'branches': {'candidate': 'keep', 'main': 'main'}, 'mirror_remote': 'keep-remote'},
     {}, False, '  main = main'),
    ('', {'exists': True, 'mirror_remote': 'https://user:tok3n@host.example/team/m.git'}, '', {},
     {'branches': {'candidate': 'cand', 'main': 'main'}, 'mirror_remote': 'https://user:tok3n@host.example/team/m.git'},
     {}, False, '  mirror_remote = https://host.example/team/m.git'),
    ('\n\n\n', {'exists': True, 'mirror_remote': 'https://user:tok3n@host.example/team/m.git'}, '', {},
     {'branches': {'candidate': 'cand', 'main': 'main'}, 'mirror_remote': 'https://user:tok3n@host.example/team/m.git'},
     {'mirror_remote': 'https://host.example/team/m.git'}, True, None),
], ids=['typed', 'defaults', 'mirror-off', 'none-typed', 'origin', 'origin-default', 'only-missing',
       'install-missing-terminal', 'install-existing-no-terminal', 'blank-main', 'default-redacts-credentials',
       'prompt-redacts-credentials'])
def test_fill_answers_asks(runtime_session, capsys, answers, record, manifest, initial, expected, prompts, tty, said):
    team = SimpleNamespace(manifest=Path('/team/manifest.toml'), m=initial)
    files = runtime_session.ports.files
    files.ensure_folder(team.manifest.parent)
    files.write_text(team.manifest, manifest)
    term = FakeTerminal(answers, tty=tty)
    runtime_session.ports.is_terminal = term.is_terminal
    runtime_session.ports.read_line = term.read_line
    _fill_answers(runtime_session, team, {'branches': {'candidate': 'cand', 'main': 'main'}, **record})
    assert team.m == expected
    output = capsys.readouterr().out
    assert 'tok3n' not in output
    if said is not None:
        assert said in output.splitlines()
    if prompts:
        for value in prompts.values():
            assert f'[{value}]' in output
    else:
        assert '[' not in output
