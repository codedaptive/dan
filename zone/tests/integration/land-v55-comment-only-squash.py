"""Real comment detection through a v5.5 landing, with fake Git blobs."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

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
    monkeypatch.setattr(cl, "git", git)
    monkeypatch.setattr(cl, "_blob", lambda tree, sha: {"aa": before, "bb": after}[sha])


def assert_waiting(world):
    assert (world.team.dir / cl.LANDING_FILE).exists()
    assert world.jj.bookmarks["main"] == "E"
    assert flow.published_rows(world) == []


def assert_published(world):
    assert not (world.team.dir / cl.LANDING_FILE).exists()
    assert world.jj.bookmarks["main"] == world.jj.bookmarks["integration"] == "M2"
    flow.assert_published_row(world, flow.COMMENT_ONLY_ROW)


@pytest.mark.parametrize("path, before, after, published", [
    ("src/a.py", "x = 1  # old\n", "x = 1  # new\n", True),
    ("README.md", "Old text\n", "New text\n", True),
    ("src/a.py", 'def f():\n    """Old."""\n', 'def f():\n    """New."""\n', False),
    ("src/a.rs", "/// ```\n/// let x = read(); // old\n/// ```\npub fn read() {}\n",
     "/// ```\n/// let x = read(); // new\n/// ```\npub fn read() {}\n", False),
    # D529: Swift's fenced blocks are comments, while a compiled @Snippet stays code.
    ("src/a.swift", "/// ```swift\n/// open() // old\n/// ```\npublic func open() {}\n",
     "/// ```swift\n/// open() // new\n/// ```\npublic func open() {}\n", True),
    ("src/a.swift", '/// Opens.\n///\n/// @Snippet(path: "a")\npublic func open() {}\n',
     '/// Opens the store.\n///\n/// @Snippet(path: "a")\npublic func open() {}\n', False),
    ("src/a.go", "package a // old\n", "package a // new\n", False),
], ids=["python-comment", "document", "python-docstring", "rust-doc-test", "swift-fence", "swift-snippet", "unknown-language"])
def test_comment_only_landing(world, monkeypatch, path, before, after, published):
    set_diff(monkeypatch, path, before, after)
    flow.land(world)
    if published:
        assert_published(world)
    else:
        assert_waiting(world)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
