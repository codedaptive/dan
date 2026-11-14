#!/opt/homebrew/bin/python3 -u
"""lock_inputs keeps only what a lock records from a manifest, so a change to anything else leaves the lock current.
Pure: no git, no files."""
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# Never created: the tests reach no queue, and a mistaken path fails there instead of reaching the live queue.
os.environ["CODETEAM_QUEUE_DIR"] = "/nonexistent/land-queue"

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_lock_inputs", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
# Import runs launchctl otherwise.
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_lock_inputs_keep_only_what_the_lock_records():
    toml = "[package]\nname = \"a\"\nversion = \"1\"\ndescription = \"d\"\n[dependencies]\nx = \"1\"\n"
    assert cl.lock_inputs("Cargo.toml", toml) == cl.lock_inputs("Cargo.toml", toml.replace("\"d\"", "\"e\""))
    assert cl.lock_inputs("Cargo.toml", toml) != cl.lock_inputs("Cargo.toml", toml.replace("x = \"1\"", "x = \"2\""))
    assert cl.lock_inputs("Cargo.toml", None) is None
    assert cl.lock_inputs("Cargo.toml", "not = [toml") == "not = [toml"
    pkg = '{"name": "a", "description": "d", "dependencies": {"x": "1"}}'
    assert cl.lock_inputs("package.json", pkg) == cl.lock_inputs("package.json", pkg.replace('"d"', '"e"'))
    assert cl.lock_inputs("package.json", pkg) != cl.lock_inputs("package.json", pkg.replace('"1"', '"2"'))
    py = "[project]\nname = \"a\"\ndescription = \"d\"\ndependencies = [\"x\"]\n"
    assert cl.lock_inputs("pyproject.toml", py) == cl.lock_inputs("pyproject.toml", py.replace("\"d\"", "\"e\""))
    assert cl.lock_inputs("pyproject.toml", py) != cl.lock_inputs("pyproject.toml", py.replace("[\"x\"]", "[\"y\"]"))
    assert cl.lock_inputs("Package.swift", "// a\n") == "// a\n"     # Swift code counts whole


if __name__ == "__main__":
    test_lock_inputs_keep_only_what_the_lock_records()
    print("all passed")
