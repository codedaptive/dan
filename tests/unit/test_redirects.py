# codechi:test zut

import pytest

from dan.hooks.words.redirects import redirects


@pytest.mark.parametrize("words, expected", [
    (['echo', 'x', '>', 'f'], (['echo', 'x'], ['f'])),
    (['echo', 'x', '>>f'], (['echo', 'x'], ['f'])),
    (['x', '&>f'], (['x'], ['f'])),
    (['x', '&>>', 'f'], (['x'], ['f'])),
    (['a', '>&', 'f'], (['a'], ['f'])),
    (['a', '>&2'], (['a'], [])),
    (['a', '>&-'], (['a'], [])),
    (['a', '2>|', 'f'], (['a'], ['f'])),
    (['cat', '<', 'in'], (['cat'], [])),
    (['cat', '<<', 'EOF'], (['cat'], [])),
    (['a', '<&3'], (['a'], [])),
    (['cd', 'X', '2>/dev/null'], (['cd', 'X'], ['/dev/null'])),
    (['git', 'commit', '-m', 'a > b'], (['git', 'commit', '-m', 'a > b'], [])),
    (['echo', '>'], (['echo'], [])),
    ([], ([], [])),
], ids=['separate-write', 'append', 'combined-write', 'combined-append',
        'dup-file', 'dup-fd', 'close-fd', 'clobber', 'input', 'heredoc', 'input-fd',
        'cd-redirect', 'quoted-comparison', 'missing-target', 'empty'])
def test_redirects_examples(words, expected):
    assert redirects(words) == expected
