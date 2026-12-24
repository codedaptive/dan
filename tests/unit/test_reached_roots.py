# codechi:test zut
"""Narrow roots by their dependency scopes."""

from dan.testsel.scope import doc_entries, reached_roots


def test_reached_roots():
    rows = [
        ("order", ["b", "c", "a"], ["a/src/lib.rs"], {"b": ["b", "a"], "a": ["a"], "c": ["c"]}, ["b", "a"]),
        ("whole-tree", ["none", "dot", "empty", "other"], ["some/file"],
         {"none": None, "dot": ["."], "empty": [""], "other": ["other"]}, ["none", "dot", "empty"]),
        ("not-excluded", ["kit"], ["kit/src/a.swift"], {"kit": ["kit!rust!generated"]}, ["kit"]),
        *((path, ["kit"], [path], {"kit": ["kit!rust!generated"]}, [])
          for path in ("kit/rust", "kit/rust/src/lib.rs", "kit/generated/a", "kitten/a")),
        ("glob", ["x", "y"], ["spec/a.rb"], {"x": ["spec/**"], "y": ["tests/**"]}, ["x"]),
        ("no-files", ["all"], [], {"all": None}, []),
        ("root-other-file", ["crates/a"], ["Makefile"], {"crates/a": ["crates/a", "scripts"]}, []),
        ("root-manifest", ["crates/a", "crates/b"], ["Cargo.toml"],
         {"crates/a": ["crates/a", "scripts"], "crates/b": ["crates/b", "scripts"]}, ["crates/a", "crates/b"]),
        ("root-lock", ["crates/a"], ["Cargo.lock"], {"crates/a": ["crates/a", "scripts"]}, ["crates/a"]),
        ("nested-workspace-manifest", ["app", "rust/crates/a"], ["rust/Cargo.toml"],
         {"app": ["app", "scripts"], "rust/crates/a": ["rust/crates/a", "scripts"]}, ["rust/crates/a"]),
    ]
    for case, roots, files, scopes, expected in rows:
        assert reached_roots(roots, files, scopes.get) == expected, case


PACKAGES = {"app", "kit", "kit/rust"}   # folders holding a Package.swift or Cargo.toml (D509)


def test_doc_entries():
    rows = [
        ("non-packages", "app", ["app!rust", "app/Sources/App", "docs/engineering", "kit", "scripts"],
         ["app!rust", "app/Sources/App", "docs/engineering", "scripts"]),
        ("whole-tree", "tools", None, None),
    ]
    for case, root, entries, expected in rows:
        assert doc_entries(root, entries, PACKAGES.__contains__) == expected, case


def test_a_dependency_document_reaches_no_dependent():
    scope = {"app": ["app!rust", "kit", "scripts"], "kit": ["kit!rust", "scripts"]}
    doc_scope = lambda root: doc_entries(root, scope[root], PACKAGES.__contains__)
    assert reached_roots(["app", "kit"], ["kit/AGENTS.md"], doc_scope) == ["kit"]


def test_a_document_in_a_folder_read_by_path_still_reaches():
    scope = lambda root: doc_entries(root, ["app", "docs/engineering"], PACKAGES.__contains__)
    assert reached_roots(["app"], ["docs/engineering/COOKBOOK.md"], scope) == ["app"]
