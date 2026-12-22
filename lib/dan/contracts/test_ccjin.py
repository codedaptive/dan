# codechi:test rit
"""Jin chooses tests up to the requested level."""
import pytest


def test_prove(project):
    jin, root = project
    proof = jin.prove(root, level="zut", base="HEAD")
    assert proof["exit"] == 0, proof["refusal"]
    assert proof["ran"] == 1
    failed = jin.prove(root, level="zit", base="HEAD")
    assert failed["exit"] == 1
    assert any(row["outcome"] == "fail" for row in failed["tests"])


@pytest.mark.parametrize("level", ["zut", "rit"])
def test_unrecorded(unrecorded_project, level):
    jin, root = unrecorded_project
    proof = jin.prove(root, level=level, base="HEAD")
    assert proof["exit"] == 0
    assert proof["refusal"] is None
    assert proof.get("fault") is None
    assert proof["ran"] == 1
    assert len(proof["tests"]) == 1
    assert proof["tests"][0]["outcome"] == "pass"


def test_unknown_level(project):
    jin, root = project
    refusal = jin.prove(root, level="unknown")
    assert refusal["exit"] == 4
    assert refusal["fault"]["reason"] == "unknown-level"
    assert "unknown" in refusal["refusal"]


def test_continue_until_terminal(scripted_jin, tmp_path):
    jin, calls = scripted_jin
    assert jin.prove(tmp_path, level="rit", base="main", within="10m")["exit"] == 4
    assert calls == [("ccjin", "prove", "--level", "rit", "--base", "main", "--within", "10m", "--json")] * 3
