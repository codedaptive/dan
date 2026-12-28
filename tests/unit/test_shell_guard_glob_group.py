# codechi:test zut
import pytest

from dan.hooks.words.glob_group import glob_group


@pytest.mark.parametrize("line,expected", [
    pytest.param("sed -f x.sed x | tee x.(s)(ed|txt)", True, id="adjacent-groups"),
    pytest.param("sed -f x.sed x | tee x.((sed|txt))", True, id="nested-alternation"),
    pytest.param("sed -f x.sed x | tee x.((sed))", True, id="nested-group"),
    pytest.param("sed -f x.sed x | tee y.x=(sed|txt)", True, id="midword-equals"),
    pytest.param("sed -f x.sed x | tee x=(sed|txt)", True, id="argument-equals"),
    pytest.param("sed -f x.sed x | tee x.$(echo s)(ed|txt)", True, id="substitution-adjacent-group"),
    pytest.param("sed -f x.sed x | tee x.(sed|txt)", True, id="glued-alternation"),
    pytest.param("sed -f x.sed x | tee x.(se)d", True, id="glued-suffix"),
    pytest.param("sed -f x.sed x | tee 'x.(sed|txt)'", False, id="quoted-group"),
    pytest.param("sed -f x.sed x | tee x(.)", False, id="trailing-qualifier"),
    pytest.param("sed -f x.sed x | tee (sed|txt)", True, id="bare-group"),
    pytest.param("sed -f x.sed x | tee ((sed|txt))", True, id="bare-nested-alternation"),
    pytest.param("sed -f x.sed x | tee ((x.sed))", True, id="bare-nested-group"),
    pytest.param("sed -f x.sed x | tee (x.sed)", False, id="bare-qualifier-list"),
    pytest.param("sed -f x.sed x | tee (x.sed| zz)", True, id="bare-spaced-alternation"),
    pytest.param("sed -f x.sed x | (cat|tee y)", False, id="subshell-after-pipe"),
    pytest.param("sed -f x.sed x; for i in 1; do (cat|tee); done", False, id="subshell-after-keyword"),
    pytest.param("(cd d && sed -f x.sed x | cat)", False, id="subshell"),
    pytest.param("( (cd d; sed -f x.sed x) )", False, id="nested-subshell"),
    pytest.param("(( i++ )); sed -f x.sed x", False, id="arithmetic-command"),
    pytest.param("sed -f x.sed $((1+2))", False, id="arithmetic-expansion"),
    pytest.param("sed -f <(cat a) x", False, id="process-substitution"),
    pytest.param("a=(x y); sed -f x.sed x", False, id="array-assignment"),
    pytest.param("a=(x|y) sed -f x.sed x", False, id="assignment-alternation"),
    pytest.param("sed -f x.sed x > $(echo y)", False, id="redirect-substitution"),
])
def test_glob_group(line, expected):
    assert glob_group(line) is expected
