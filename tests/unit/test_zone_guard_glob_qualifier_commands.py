# codechi:test zut
import pytest

from dan.hooks.zone_guard.glob_qualifier_commands import glob_qualifier_commands


@pytest.mark.parametrize("command,expected,by_name", [
    pytest.param("if(e:'git config --global x.y z':Z+f)", ["git config --global x.y z"], None,
                 id="keyword-unread-after-body"),
    pytest.param("then(e:'git config --global x.y z':$y)", ["git config --global x.y z"], None,
                 id="keyword-expansion-after-body"),
    pytest.param("if(+f)", None, True, id="keyword-function"),
    pytest.param("if(e:'git config --global x.y z':+f)", None, True, id="keyword-body-then-function"),
    pytest.param("echo { if(+f)", None, True, id="brace-keyword-function"),
    pytest.param("if(echo $(x))", [], None, id="keyword-subshell-substitution"),
    pytest.param("if(true)", [], None, id="keyword-subshell"),
    pytest.param("ls !(node_modules)", [], None, id="unclosed-attribute"),
    pytest.param("git for-each-ref --format=%(refname:short)", [], None, id="format-percent"),
    pytest.param("echo a(e_x$y)", None, False, id="unclosed-expansion"),
    pytest.param("echo *(o+f)", None, True, id="sort-function"),
    pytest.param("echo *(e:'ls':)", ["ls"], None, id="safe-exec"),
])
def test_glob_qualifier_commands(command, expected, by_name):
    if by_name is None:
        assert glob_qualifier_commands(command) == expected
    else:
        with pytest.raises(ValueError) as error:
            glob_qualifier_commands(command)
        assert getattr(error.value, "by_name", None) is by_name
