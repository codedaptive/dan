# codechi:test zit
import pytest
from dan.model.errors import JjError
from dan.paths.wuji import GIT


@pytest.mark.parametrize("refs,expected", [
    pytest.param("refs/wuji/squash/a c001 kchange-one\nrefs/wuji/squash/b c999 other\n",
                 ("a", "kchange-one", "c001"), id="zone-ref"),
    pytest.param("refs/wuji/request-squash/a/request-1 c002 kchange-two\n",
                 ("a", "kchange-two", "c002"), id="request-ref-gives-zone"),
    pytest.param("refs/wuji/squash/a c003 other\n", " names 0 squashes at refs/wuji/squash/", id="none"),
    pytest.param("refs/wuji/squash/a c004 kchange-four\nrefs/wuji/squash/b c005 kchange-five\n",
                 " names 2 squashes", id="two-match"),
])
def test_squash_by_change(wire, ccwuji_case, refs, expected):
    repo, calls, answers, run = ccwuji_case
    args = (
        "for-each-ref",
        "--format=%(refname) %(objectname) %(trailers:key=Wuji-Change-Id,valueonly,separator=)",
        "refs/wuji/squash/",
        "refs/wuji/request-squash/",
    )
    answers[args] = (0, refs)
    try:
        result = wire(run).squash_by_change(repo, "kchange")
    except JjError as error:
        result = str(error)
    if isinstance(expected, str):
        assert isinstance(result, str) and expected in result
    else:
        assert result == expected
    assert calls == [([GIT, *args], repo)]
