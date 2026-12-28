# codechi:test zut
import pytest

from dan.paths.expand_home_or_literal import expand_home_or_literal
from dan.paths.home import expand_home


@pytest.mark.parametrize('path, lookup_raises, expected', [
    ('~/x\0', False, '~/x\0'),
    ('~\0', False, '~\0'),
    ('~bob\0/x', False, '~bob\0/x'),
    ('~/x', False, '/home/fixture/x'),
    ('~bob/x', False, '/users/bob/x'),
    ('/abs', False, '/abs'),
    ('~bob/x', True, '~bob/x'),
])
def test_expand_home_or_literal(path, lookup_raises, expected):
    calls = []

    def named_user(user):
        calls.append(user)
        if lookup_raises:
            raise ValueError('lookup failed')
        return '/users/bob' if user == 'bob' else None

    assert expand_home_or_literal(path, '/home/fixture', named_user) == expected
    if '\0' in path:
        assert calls == []


def test_expand_home_rejects_nul():
    with pytest.raises(ValueError):
        expand_home('~\0', '/home/fixture', lambda u: None)
