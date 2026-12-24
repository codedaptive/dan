# codechi:test rit
"""Jin chooses tests up to the requested level."""

import pytest

from dan.model.errors import JinError
from dan.model.jin_queue_unavailable import JinQueueUnavailable


@pytest.mark.parametrize("level", ["zut", "zit"])
def test_prove(project, level):
    jin, root = project
    proof = jin.prove(root, level=level, base="HEAD")
    assert (proof["exit"], proof["fault"]["reason"], proof["ran"], proof["tests"]) == (4, "ting-not-ready", 0, [])


def test_proven(project):
    jin, root = project
    answer = jin.proven(root, level="zut")
    assert answer["exit"] in (0, 1)
    assert isinstance(answer["findings"], list)


def test_unknown_level(project):
    jin, root = project
    refusal = jin.prove(root, level="unknown")
    assert refusal["exit"] == 4 and "unknown" in refusal["refusal"]


@pytest.mark.parametrize("scripted_jin,exit_code", [
    pytest.param((5, 4), 4, id="second-terminal"),
    pytest.param((5, 5, 4), 5, id="second-continue"),
], indirect=["scripted_jin"])
def test_prove_at_most_two_tries(scripted_jin, exit_code, tmp_path):
    jin, calls = scripted_jin
    assert jin.prove(tmp_path, level="rit", base="main", within="10m")["exit"] == exit_code
    assert calls == [("ccjin", "prove", "--level", "rit", "--base", "main", "--within", "10m", "--json")] * 2


@pytest.mark.parametrize("text,expected", [
    pytest.param('levels = ["zut", "zit", "rit"]\n[[zone]]\nname = "x"\n', ["zut", "zit", "rit"], id="declared"),
    pytest.param(None, None, id="missing"),
    pytest.param('levels = [\n', None, id="bad-toml"),
    pytest.param('tools = ["git"]\n', None, id="no-levels"),
    pytest.param('levels = "zut"\n', None, id="not-a-list"),
    pytest.param('levels = ["zut", 3]\n', None, id="non-string"),
])
def test_declared_levels(levels_jin, text, expected):
    jin, root, write = levels_jin
    write(text)
    assert jin.declared_levels(root) == expected


@pytest.mark.parametrize("verb,args,kwargs", [
    pytest.param("prove", (), {"level": "zut"}, id="prove"),
    pytest.param("proven", (), {"level": "zut"}, id="proven"),
    pytest.param("tests_for", (["tests/test_a.py"],), {}, id="tests-for"),
])
def test_queue_unavailable(queueless_jin, verb, args, kwargs):
    jin, root = queueless_jin
    with pytest.raises(JinQueueUnavailable) as error:
        getattr(jin, verb)(root, *args, **kwargs)
    assert isinstance(error.value, JinError)
    assert "build queue unavailable" in str(error.value)
