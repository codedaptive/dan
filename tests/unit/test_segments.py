# codechi:test zut

import pytest

from dan.hooks.words.segments import segments
from dan.hooks.zone_guard.enclosed_segments import enclosed_segments


@pytest.mark.parametrize("command, expected", [
    ('cd H 2>&1 && git commit', [('cd H 2>&1', ['cd', 'H', '2>&1'], '&&'), ('git commit', ['git', 'commit'], '')]),
    ('a >&2; b', [('a >&2', ['a', '>&2'], ';'), ('b', ['b'], '')]),
    ('a >& f; b', [('a >& f', ['a', '>&', 'f'], ';'), ('b', ['b'], '')]),
    ('x &>f & y', [('x &>f', ['x', '&>f'], '&'), ('y', ['y'], '')]),
    ('x &>> f', [('x &>> f', ['x', '&>>', 'f'], '')]),
    ('a <&3 | b', [('a <&3', ['a', '<&3'], '|'), ('b', ['b'], '')]),
    ('a >|f | b', [('a >|f', ['a', '>|f'], '|'), ('b', ['b'], '')]),
    ('cd O & >/dev/null && g', [('cd O', ['cd', 'O'], '&'), ('>/dev/null', ['>/dev/null'], '&&'), ('g', ['g'], '')]),
    ("echo 'x >' & y", [("echo 'x >'", ['echo', 'x >'], '&'), ('y', ['y'], '')]),
    ('a & b', [('a', ['a'], '&'), ('b', ['b'], '')]),
    ('a |& b', [('a', ['a'], '|&'), ('b', ['b'], '')]),
    ('a && >f', [('a', ['a'], '&&'), ('>f', ['>f'], '')]),
    ('x 2>&1|y', [('x 2>&1', ['x', '2>&1'], '|'), ('y', ['y'], '')]),
    ("f --what 'a > b; c | d'", [("f --what 'a > b; c | d'", ['f', '--what', 'a > b; c | d'], '')]),
    ("f --what 'a 2>&1 b'", [("f --what 'a 2>&1 b'", ['f', '--what', 'a 2>&1 b'], '')]),
], ids=['fd-dup-and', 'fd-dup-semicolon', 'file-dup-semicolon', 'combined-background',
        'combined-append', 'input-fd-pipe', 'clobber-pipe', 'spaced-background-redirect',
        'quoted-operator-background', 'background', 'pipe-stderr', 'and-redirect',
        'fd-dup-adjacent-pipe', 'quoted-separators', 'quoted-fd-dup'])
def test_segments_examples(command, expected):
    assert segments(command) == expected


@pytest.mark.parametrize("command, expected", [
    ('cat d | { true; patch -p0; }', [False, True, True]),
    ('cat d | { true; }; patch -p0', [False, True, False]),
    ('cat d | ( echo ")"; patch -p0 )', [False, True, True]),
    ('cat d | ( echo ); patch -p0 ")"', [False, True, False]),
    ('cat d | while read l; do patch -p0; done', [False, True, True, True]),
    ('cat d | while read l; do patch -p0; done < x', [False, False, False, False]),
    ('cat d | echo for; true; patch -p0; echo done', [False, False, False, False, False]),
    ('cat d | echo $(true; patch -p0)', [False, False, True, True]),
    ('cat d | echo `true "a\nb"; patch -p0`', [False, False, False]),
    ('cat d | echo `true; patch -p0`', [False, False, True]),
    ('cat d | echo <(true; patch -p0)', [False, False, True]),
    ('cat d | (<(true; patch -p0))', [False, False, True]),
    ('cat d | "{" true; patch -p0; "}"', [False, False, False]),
    ('cat d "|" { true; patch -p0; }', [False, False, False]),
    ('echo x; { true; patch -p0; }', [False, False, False]),
    ('cat d | { exec 0< e; patch -p0; }', [False, False, False]),
    ('cat d | { while read l; do patch -p0; done < x; }', [False, False, False, False]),
    ('c=exec; cat d | { $c 0< y; patch -p0; }', [False, False, False, False]),
    ('cat d | { command patch -p0; }', [False, False]),
    ('cat d | { zmodload zsh/system; sysopen -r -u 0 e; patch -p0; }', [False, False, False, False]),
    ('cat d | { coproc patch -p0; }', [False, False]),
    ('cat d | { read -k 3 x; patch -p0; }', [False, False, False]),
    ('cat d | { patch -p0 & patch -p0; }', [False, False, False]),
    ('cat d | { true; patch -p0; }; true &', [False, False, False, False]),
    ('cat d | { read +k 3 x; patch -p0; }', [False, False, False]),
    ('cat d | { true; git credential fill; patch -p0; }', [False, False, False, False]),
    ('cat d | { noglob exec 0< e; patch -p0; }', [False, False, False]),
    ('cat d | { command -p -- exec 0< e; patch -p0; }', [False, False, False]),
    ('cat d | { noglob $c 0< e; patch -p0; }', [False, False, False]),
    ('cat d | { $c= 0< e; patch -p0; }', [False, False, False]),
    ('cat d | { command -$c 0< e; patch -p0; }', [False, False, False]),
    ('cat d | { a+=x . e; patch -p0; }', [False, False, False]),
    ('cat d | { 0<e . f; patch -p0; }', [False, False, False]),
    ('cat d | { `echo exec` 0< e; patch -p0; }', [False, False, False]),
    ('cat d | { `cat k` 0< e; patch -p0; }', [False, False, False]),
    ('cat d | echo `exec 0< e; patch -p0`', [False, False, False]),
    ("cat d | { true; sh -c 'exec 0<e; patch -p0'; }", [False, False, False]),
    ("cat d | { true; sh -c 'e\\xec 0<e; patch -p0'; }", [False, False, False]),
    ('cat d | { true; sh -c "\'exec\' 0<e; patch -p0"; }', [False, False, False]),
    ("cat d | { true; sh -c 'ex\"\"ec 0<e; patch -p0'; }", [False, False, False]),
    ('cat d | echo `true; `cat k` 0< e; patch -p0`', [False, False, False, False]),
])
def test_enclosed_segments(command, expected):
    assert enclosed_segments(command) == expected
