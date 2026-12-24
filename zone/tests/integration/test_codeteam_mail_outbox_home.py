# codechi:test zit
import pytest

from dan.adapters.files import LocalFiles
from dan.fakes.clock import FakeClock
from dan.team.mail_route import MailRoute
from dan.testing.home_root_clean import assert_home_root_clean


@pytest.mark.parametrize('old_entries, expected_entries, expected_old, expected_refused', [
    pytest.param([], ['1000000000-42.json'], None, None, id='fresh'),
    pytest.param(['1-1.json', '2-1.json', 'refused/0-1.json'],
                 ['1-1.json', '1000000000-42.json', '2-1.json', 'refused'],
                 None, ['0-1.json'], id='old-adopted'),
    pytest.param(['1-1.json'], ['1-1.json', '1000000000-42.json'], None, None, id='old-no-refused'),
    pytest.param(['1-1.json', '.2-1.json'], ['1-1.json', '1000000000-42.json'],
                 ['.2-1.json'], None, id='dot-file'),
])
def test_queue(tmp_path, old_entries, expected_entries, expected_old, expected_refused):
    old = tmp_path / 'devlop/.codeteam-mail-outbox'
    box = tmp_path / '.local/state/codeteam/mail-outbox'
    for name in old_entries:
        path = old / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{}')
    clock = FakeClock(now=1.0)
    emitted = []
    route = MailRoute(LocalFiles(), clock, str(tmp_path), str(tmp_path), 'alpha', 42, {}, emitted.append)
    args = ['say', 'manifest', 'general', 'creator', 'NOTE', 'someone', 'hi']
    route.queue('omega', str(tmp_path / 'devlop/x/v2/bin/codeteam2'), args)
    assert box.is_dir()
    assert sorted(path.name for path in box.iterdir()) == expected_entries
    assert (sorted(path.name for path in old.iterdir()) if old.exists() else None) == expected_old
    assert (sorted(path.name for path in (box / 'refused').iterdir())
            if (box / 'refused').exists() else None) == expected_refused
    if not old_entries:
        assert not (tmp_path / 'devlop').exists()
    if expected_refused is not None:
        clock.sleep(1)
        route.queue('omega', str(tmp_path / 'devlop/x/v2/bin/codeteam2'), args)
        assert sorted(path.name for path in (box / 'refused').iterdir()) == ['0-1.json']
        assert sorted(path.name for path in box.iterdir()) == [
            '1-1.json', '1000000000-42.json', '2-1.json', '2000000000-42.json', 'refused',
        ]
    assert_home_root_clean(tmp_path, ['.codeteam-mail-outbox'] if old_entries else [])
