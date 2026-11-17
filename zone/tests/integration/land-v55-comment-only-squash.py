"""Real comment detection through a v5.5 landing, with fake Git blobs."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

loader = importlib.machinery.SourceFileLoader("comment_flow", str(Path(__file__).with_name("land-v55-comment-only.py")))
spec = importlib.util.spec_from_loader(loader.name, loader)
flow = importlib.util.module_from_spec(spec)
loader.exec_module(flow)
cl = flow.cl
world = flow.world


def set_diff(monkeypatch, path, before, after):
    raw = f":100644 100644 aa bb M\0{path}\0"
    def git(tree, *args, **kwargs):
        return SimpleNamespace(returncode=0, stdout=raw if args[:3] == ("diff", "--raw", "-z") else "")
    fake_git = Mock(side_effect=git)
    monkeypatch.setattr(cl, "git", fake_git)
    monkeypatch.setattr(cl, "_blob", lambda tree, sha: {"aa": before, "bb": after}[sha])
    return fake_git


def assert_waiting(world):
    assert (world.team.dir / cl.LANDING_FILE).exists()
    assert world.jj.bookmarks["main"] == "E"
    assert flow.published_rows(world) == []


def assert_published(world):
    assert not (world.team.dir / cl.LANDING_FILE).exists()
    assert world.jj.bookmarks["main"] == world.jj.bookmarks["integration"] == "M2"
    flow.assert_published_row(world, flow.COMMENT_ONLY_ROW)


def test_python_comment_squash_publishes(world, monkeypatch):
    set_diff(monkeypatch, "src/a.py", "x = 1  # old\n", "x = 1  # new\n")
    flow.land(world)
    assert_published(world)


def test_document_only_squash_publishes(world, monkeypatch):
    set_diff(monkeypatch, "README.md", "Old text\n", "New text\n")
    flow.land(world)
    assert_published(world)


def test_python_docstring_change_waits(world, monkeypatch):
    set_diff(monkeypatch, "src/a.py", 'def f():\n    """Old."""\n', 'def f():\n    """New."""\n')
    flow.land(world)
    assert_waiting(world)


def test_rust_doc_test_comment_change_waits(world, monkeypatch):
    before = "/// ```\n/// let x = read(); // old\n/// ```\npub fn read() {}\n"
    set_diff(monkeypatch, "src/a.rs", before, before.replace("// old", "// new"))
    flow.land(world)
    assert_waiting(world)


def test_swift_fenced_doc_block_change_publishes(world, monkeypatch):
    # D529: Swift compiles no ``` block in a doc comment, so a change inside one is comment-only.
    before = "/// ```swift\n/// open() // old\n/// ```\npublic func open() {}\n"
    set_diff(monkeypatch, "src/a.swift", before, before.replace("// old", "// new"))
    flow.land(world)
    assert_published(world)


def test_swift_compiled_snippet_change_waits(world, monkeypatch):
    # D529: a doc comment naming a compiled snippet (@Snippet) stays code, prose and all.
    before = "/// Opens.\n///\n/// @Snippet(path: \"a\")\npublic func open() {}\n"
    set_diff(monkeypatch, "src/a.swift", before, before.replace("Opens.", "Opens the store."))
    flow.land(world)
    assert_waiting(world)


def test_unknown_language_comment_change_waits(world, monkeypatch):
    set_diff(monkeypatch, "src/a.go", "package a // old\n", "package a // new\n")
    flow.land(world)
    assert_waiting(world)


def test_squash_diff_uses_parent_and_squash_commit(world, monkeypatch):
    git = set_diff(monkeypatch, "src/a.py", "x = 1 # old\n", "x = 1 # new\n")
    flow.land(world)
    git.assert_any_call(world.team.repo, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", "S^", "S", check=False)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
