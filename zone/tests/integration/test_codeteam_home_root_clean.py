# codechi:test zit
import pytest

from dan.testing.home_root_clean import assert_home_root_clean


@pytest.mark.parametrize('entries, set_up, expected', [
    pytest.param(['team-y'], [], 'home root not clean: team-y', id='stray'),
    pytest.param(['team-y', 'team-x'], [], 'home root not clean: team-x, team-y', id='sorted-strays'),
    pytest.param(['team-z/'], [], 'home root not clean: team-z', id='stray-folder'),
    pytest.param(['team-x'], ['team-x'], None, id='set-up'),
    pytest.param(None, [], None, id='no-devlop'),
    pytest.param(['.codeteam-x'], [], 'home root not clean: .codeteam-x', id='hidden-stray'),
])
def test_assert_home_root_clean(tmp_path, entries, set_up, expected):
    if entries is not None:
        devlop = tmp_path / 'devlop'
        devlop.mkdir()
        for name in entries:
            if name.endswith('/'):
                (devlop / name).mkdir()
            else:
                (devlop / name).touch()
    if expected is None:
        assert assert_home_root_clean(tmp_path, set_up) is None
    else:
        with pytest.raises(AssertionError) as error:
            assert_home_root_clean(tmp_path, set_up)
        assert str(error.value) == expected
