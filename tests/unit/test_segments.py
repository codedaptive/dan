import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("segments", ROOT / "share" / "claude-hooks" / "segments.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
segments = module.segments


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
