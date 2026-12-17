# codechi:test zit
"""Unscoped file reach through the shared interface and in-memory Git history."""
import pytest

from dan.integration.unscoped_reach import unscoped_reach


@pytest.fixture
def unscoped_case(tmp_path, worktree_history):
    repo = str(tmp_path)
    files, git = worktree_history.files, worktree_history.git
    git.init(repo)

    def lock(a_deps, c_deps):
        entry = '[[package]]\nname = "{}"\nversion = "1.0.0"\ndependencies = [{}]\n'
        return "version = 3\n\n" + "\n".join(
            entry.format(n, ", ".join(f'"{d}"' for d in deps))
            for n, deps in (("a", a_deps), ("b", ["a"]), ("c", c_deps), ("d", []))
        )

    def owners(folder):
        return {"crates/a": {"za"}, "crates/b": {"zb"}}.get(folder, set())

    files.write(tmp_path / "Cargo.toml", '[workspace]\nmembers = ["crates/*"]\n')
    for name in "abcd":
        folder = tmp_path / "crates" / name
        files.ensure_folder(folder)
        files.write(folder / "Cargo.toml", f'[package]\nname = "{name}"\nversion = "1.0.0"\n')
    first = worktree_history.commit(repo, "Cargo.lock", lock([], []))
    second = worktree_history.commit(repo, "Cargo.lock", lock(["d"], []))
    tip = worktree_history.commit(repo, "Cargo.lock", lock(["d"], ["d"]))
    refs = {"first": first, "second": second, "tip": tip, None: None}

    def query(path, base, current):
        git.checkout(repo, refs[current], detached=True)
        return unscoped_reach(tmp_path, path, refs[base], (".md",), owners, ports=worktree_history)

    return query


@pytest.mark.parametrize("path,base,current,expected", [
    ("docs/lanes/tools.md", "first", "tip", set()),
    ("Makefile", "first", "tip", set()),
    ("Cargo.lock", None, "tip", None),
    ("Cargo.lock", "first", "second", {"za"}),
    ("Cargo.lock", "second", "tip", None),
], ids=["document", "other-file-no-kit", "no-base", "owned-crate", "unowned-crate"])
def test_unscoped_reach(path, base, current, expected, unscoped_case):
    assert unscoped_case(path, base, current) == expected
