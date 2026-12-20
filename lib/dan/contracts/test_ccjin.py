# codechi:test rit
"""Jin chooses tests up to the requested level."""


def test_prove(project):
    jin, root = project
    proof = jin.prove(root, level="zut", base="HEAD")
    assert proof["exit"] == 0, proof["refusal"]
    assert proof["ran"] == 1
    failed = jin.prove(root, level="zit", base="HEAD")
    assert failed["exit"] == 1
    assert any(row["outcome"] == "fail" for row in failed["tests"])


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
