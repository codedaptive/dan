"""Contracts for reusing test-file walks without reusing their resolution."""
import ast
import hashlib
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest


@pytest.fixture
def repo(monkeypatch):
    cl = importlib.import_module("land-v55-setup").load_entry("cl_loaded_test_files_unit")
    first = {
        "tests/unit/a_test.py": "import helper\n",
        "tests/unit/b_test.py": "import support\n",
        "tests/helpers/helper.py": "VALUE = 1\n",
        "elsewhere/helper.py": "VALUE = 1\n",
        "tests/shared/support.py": "VALUE = 2\n",
    }
    commits = {"first": first, "changed": {**first, "tests/unit/a_test.py": "import helper\n# changed\n"}}
    blobs = {hashlib.sha1(source.encode()).hexdigest(): source.encode()
             for tree in commits.values() for source in tree.values()}
    reads = []

    def run(args, **kwargs):
        if args[:3] == ["git", "ls-tree", "-r"] and args[-1] in commits:
            lines = [f"100644 blob {hashlib.sha1(source.encode()).hexdigest()}\t{path}\n"
                     for path, source in commits[args[-1]].items()]
            out = "".join(lines).encode()
        elif args == ["git", "cat-file", "--batch"]:
            out = b""
            for obj in kwargs["input"].decode().splitlines():
                reads.append(obj)
                if ":" in obj:
                    commit, path = obj.split(":", 1)
                    source = commits.get(commit, {}).get(path)
                    data = source.encode() if source is not None else None
                else:
                    data = blobs.get(obj)
                if data is None:
                    out += f"{obj} missing\n".encode()
                else:
                    oid = hashlib.sha1(data).hexdigest()
                    out += f"{oid} blob {len(data)}\n".encode() + data + b"\n"
        else:
            return SimpleNamespace(returncode=1, stdout="" if kwargs.get("text") else b"")
        return SimpleNamespace(returncode=0, stdout=out.decode() if kwargs.get("text") else out)

    monkeypatch.setattr(cl.subprocess, "run", run)
    return cl, SimpleNamespace(repo="/repo"), reads


@pytest.mark.parametrize(
    "second_commit,second_files,expected,second_reads",
    [
        pytest.param("first", ["tests/unit/a_test.py", "tests/unit/b_test.py", "tests/helpers/helper.py",
                               "tests/shared/support.py"],
                     [["tests/helpers/helper.py", "tests/shared/support.py"],
                      ["tests/helpers/helper.py", "tests/shared/support.py"]], 0, id="same-commit"),
        pytest.param("changed", ["tests/unit/a_test.py", "tests/unit/b_test.py", "tests/helpers/helper.py",
                                 "tests/shared/support.py"],
                     [["tests/helpers/helper.py", "tests/shared/support.py"],
                      ["tests/helpers/helper.py", "tests/shared/support.py"]], 1, id="one-changed-blob"),
        pytest.param("first", ["tests/unit/a_test.py", "tests/unit/b_test.py", "elsewhere/helper.py",
                               "tests/shared/support.py"],
                     [["tests/helpers/helper.py", "tests/shared/support.py"],
                      ["elsewhere/helper.py", "tests/shared/support.py"]], None, id="helper-moved"),
        pytest.param("first", ["tests/unit/a_test.py", "tests/unit/b_test.py", "tests/shared/support.py"],
                     [["tests/helpers/helper.py", "tests/shared/support.py"], ["tests/shared/support.py"]],
                     None, id="helper-gone"),
    ],
)
def test_loaded_test_files(repo, second_commit, second_files, expected, second_reads):
    cl, team, reads = repo
    first_files = ["tests/unit/a_test.py", "tests/unit/b_test.py", "tests/helpers/helper.py",
                   "tests/shared/support.py"]
    with patch.object(ast, "parse", wraps=ast.parse) as parse:
        first = cl.loaded_test_files(team, "first", ["tests/unit"], first_files)
        before, parsed = len(reads), parse.call_count
        second = cl.loaded_test_files(team, second_commit, ["tests/unit"], second_files)
        second_parses = parse.call_count - parsed
    assert [first, second] == expected
    if second_reads is not None:
        assert len(reads) - before == second_reads
        assert second_parses == second_reads


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
