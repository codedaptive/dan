# codechi:test zit
import pytest

from zone_guard_scratch_fixtures import guard, scratch


@pytest.mark.parametrize("command,refused,token", [
    pytest.param("parallel --rpl 'x+ s/a/b/' 'echo x+' ::: a", True,
                 "cannot tell what `parallel` runs", id="rpl-plus-tag"),
    pytest.param("parallel --rpl 'a.b s/a/b/' 'echo a.b' ::: a", True,
                 "cannot tell what `parallel` runs", id="rpl-dot-tag"),
    pytest.param("parallel --rpl '{a.b} s/a/b/' 'echo {a.b}' ::: a", True,
                 "cannot tell what `parallel` runs", id="rpl-braced-dot-tag"),
    pytest.param("parallel --rpl '{a|b} s/a/b/' 'echo {a|b}' ::: a", True,
                 "cannot tell what `parallel` runs", id="rpl-braced-pipe-tag"),
    pytest.param("parallel --rpl '{g} s/a/b/' 'echo {g}' ::: a", False, None, id="rpl-braced-word-control"),
    pytest.param("parallel --rpl 'U_1 s/a/b/' 'echo U_1' ::: a", False, None, id="rpl-underscore-word-control"),
])
def test_parallel_rpl(guard, command, refused, token):
    guard(command, refused, token)
