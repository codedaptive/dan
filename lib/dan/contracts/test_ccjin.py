# codechi:test rit
"""Jin chooses tests up to the requested level."""

import pytest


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
