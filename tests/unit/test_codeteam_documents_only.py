import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_documents_only import documents_only


def _unexpected_call(_path):
    raise AssertionError("filesystem callback must not be called")


@pytest.mark.parametrize("entry,is_file,suffixes,triples,expected", [
    pytest.param(".", None, (".md",), None, ["."], id="root-dot"),
    pytest.param("", None, (".md",), None, ["."], id="root-empty"),
    pytest.param("docs/PLUGIN_A.md", True, (".md", ".txt"), None, ["docs/PLUGIN_A.md"], id="markdown"),
    pytest.param("docs/notes.txt", True, (".md", ".txt"), None, ["docs/notes.txt"], id="text"),
    pytest.param("src/main.py", True, (".md", ".txt"), None, ["."], id="source"),
    pytest.param("docs.md/main", True, (".md", ".txt"), None, ["."], id="suffix-in-parent"),
    pytest.param("docs", False, (".md", ".txt"),
                 [("docs", ["guide"], ["readme.md", "notes.txt"]), ("docs/guide", [], ["intro.md"])],
                 ["docs"], id="document-tree"),
    pytest.param("docs", False, (".md",), [("docs", [], [".git", "readme.md"])], ["docs"], id="git-name"),
    pytest.param("docs", False, (".md",), [("docs", [], ["readme.md", "main.py"])], ["."], id="top-code"),
    pytest.param("docs", False, (".md",),
                 [("docs", ["guide"], ["readme.md"]), ("docs/guide", [], [".gitkeep"])], ["."], id="hidden-code"),
    pytest.param("docs", False, (".md",), [("docs", [], [])], ["docs"], id="empty-folder"),
    pytest.param("docs", False, (".md",), [], ["docs"], id="empty-walk"),
])
def test_documents_only(entry, is_file, suffixes, triples, expected):
    path = object()
    file_callback = _unexpected_call if is_file is None else {path: is_file}.__getitem__
    walk_callback = _unexpected_call if triples is None else {path: triples}.__getitem__
    assert documents_only(entry, path, suffixes, file_callback, walk_callback) == expected


def test_git_subdirectories_are_pruned_in_place_at_each_level():
    path = object()
    top_subdirs = [".git", "guide", "assets"]
    lower_subdirs = ["examples", ".git"]
    triples = [("docs", top_subdirs, []), ("docs/guide", lower_subdirs, ["intro.md"])]
    assert documents_only("docs", path, (".md",),
                          {path: False}.__getitem__, {path: triples}.__getitem__) == ["docs"]
    assert top_subdirs == ["guide", "assets"]
    assert lower_subdirs == ["examples"]


def test_walk_stops_after_first_non_document_triple():
    path = object()

    def triples():
        yield ("docs", ["guide"], ["readme.md"])
        yield ("docs/guide", [], ["main.py"])
        raise AssertionError("walk consumed past the non-document")

    assert documents_only("docs", path, (".md",),
                          {path: False}.__getitem__, {path: triples()}.__getitem__) == ["."]
