# codechi:test zut
"""Lock inputs exclude manifest edits that leave the generated lock unchanged."""
from dan.landing.queue.restore import lock_inputs


def test_lock_inputs_keep_only_what_the_lock_records():
    toml = "[package]\nname = \"a\"\nversion = \"1\"\ndescription = \"d\"\n[dependencies]\nx = \"1\"\n"
    assert lock_inputs("Cargo.toml", toml) == lock_inputs("Cargo.toml", toml.replace("\"d\"", "\"e\""))
    assert lock_inputs("Cargo.toml", toml) != lock_inputs("Cargo.toml", toml.replace("x = \"1\"", "x = \"2\""))
    assert lock_inputs("Cargo.toml", None) is None
    assert lock_inputs("Cargo.toml", "not = [toml") == "not = [toml"
    pkg = '{"name": "a", "description": "d", "dependencies": {"x": "1"}}'
    assert lock_inputs("package.json", pkg) == lock_inputs("package.json", pkg.replace('"d"', '"e"'))
    assert lock_inputs("package.json", pkg) != lock_inputs("package.json", pkg.replace('"1"', '"2"'))
    py = "[project]\nname = \"a\"\ndescription = \"d\"\ndependencies = [\"x\"]\n"
    assert lock_inputs("pyproject.toml", py) == lock_inputs("pyproject.toml", py.replace("\"d\"", "\"e\""))
    assert lock_inputs("pyproject.toml", py) != lock_inputs("pyproject.toml", py.replace("[\"x\"]", "[\"y\"]"))
    assert lock_inputs("Package.swift", "// a\n") == "// a\n"     # Swift code counts whole
