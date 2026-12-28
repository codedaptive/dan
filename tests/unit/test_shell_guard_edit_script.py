# codechi:test zut
import pytest

from dan.hooks.harness_guard.edit_script import edit_script


@pytest.mark.parametrize("plain,expected", [
    pytest.param(["sed", "--in", "s", "f"], (True, {2}), id="sed-long-in-place-prefix"),
    pytest.param(["sed", "--in-pl=.b", "s", "f"], (True, {2}), id="sed-long-in-place-prefix-suffix"),
    pytest.param(["sed", "-i", "--fi=g.sed", "f"], (True, {2}), id="sed-long-file-prefix-glued"),
    pytest.param(["sed", "-i", "--fi", "g.sed", "f"], (True, {3}), id="sed-long-file-prefix"),
    pytest.param(["sed", "-i", "--expr=s", "f"], (True, {2}), id="sed-long-expression-prefix-glued"),
    pytest.param(["sed", "-i", "--expr", "s", "f"], (True, {3}), id="sed-long-expression-prefix"),
    pytest.param(["sed", "-i", "s/x//", "f"], (True, {2}), id="sed-i"),
    pytest.param(["sed", "-Ei", "s", "f"], (True, {2}), id="sed-cluster"),
    pytest.param(["sed", "-i.bak", "s", "f"], (True, {2}), id="sed-suffix"),
    pytest.param(["sed", "-i", "", "s", "f"], (True, {2, 3}), id="sed-bsd-empty-suffix"),
    pytest.param(["sed", "-I", "", "s", "f"], (True, {2, 3}), id="sed-bsd-capital-i-empty-suffix"),
    pytest.param(["sed", "-I.bak", "s", "f"], (True, {2}), id="sed-bsd-capital-i-suffix"),
    pytest.param(["gsed", "-i", "s", "f"], (True, {2}), id="gsed-i"),
    pytest.param(["sed", "-x", "s", "f"], (True, {2}), id="sed-unknown-letter-in-place"),
    pytest.param(["gsed", "-I", "s", "f"], (True, {2}), id="gsed-capital-i"),
    pytest.param(["sed", "-l", "5", "-i", "s", "f"], (True, {4}), id="sed-line-length-short"),
    pytest.param(["gsed", "-l", "x", "-I", "f"], (True, {4}), id="gsed-l-value-then-capital-i"),
    pytest.param(["gsed", "-lI", "f"], (False, {2}), id="gsed-l-glued-capital-i-value"),
    pytest.param(["gsed", "-l", "-I", "f"], (False, {3}), id="gsed-l-takes-capital-i"),
    pytest.param(["sed", "-l", "x", "f"], (False, {2}), id="sed-bsd-l-flag-unchanged"),
    pytest.param(["sed", "--line-length", "5", "-i", "s", "f"], (True, {4}), id="sed-line-length-long"),
    pytest.param(["sed", "--in-place=.b", "s", "f"], (True, {2}), id="sed-long-suffix"),
    pytest.param(["sed", "-e", "s", "-e", "t", "f"], (False, {2, 4}), id="sed-expressions"),
    pytest.param(["sed", "-i", "--", "s", "f"], (True, {3}), id="sed-end-options"),
    pytest.param(["perl", "-pi", "-e", "s", "f"], (True, {3}), id="perl-pi"),
    pytest.param(["perl", "-i", "-Mstrict", "-e", "s", "f"], (True, {4}), id="perl-module"),
    pytest.param(["perl", "-pi", "prog.pl", "f"], (True, {2}), id="perl-program-file"),
    pytest.param(["do", "sed", "-Ei", "s", "f"], (True, {3}), id="do-sed"),
    pytest.param(["then", "perl", "-pi", "-e", "s", "f"], (True, {4}), id="then-perl"),
])
def test_edit_script(plain, expected):
    assert edit_script(plain) == expected
