# codechi:test zit
import re

import pytest


@pytest.mark.parametrize("literal_env", [None, "1"], ids=["env-absent", "env-on"])
@pytest.mark.parametrize(
    "operation, target, paths, expected",
    [
        pytest.param("clean", ":req", (":req/file", ":req/nested/file", ":reqx/file", "req/file", "other/file"),
                     {":reqx/file": "??", "req/file": "??", "other/file": "??"}, id="clean-colon"),
        pytest.param("clean", "[slug]", ("[slug]/file", "[slug]x/file", "s/file", "l/file", "u/file", "g/file"),
                     {"[slug]x/file": "??", "s/file": "??", "l/file": "??", "u/file": "??", "g/file": "??"},
                     id="clean-brackets"),
        pytest.param("restore", ":req/file", (":req/file", ":req/filex", "req/file", "other/file"),
                     {":req/filex": " M", "req/file": " M", "other/file": " M"}, id="restore-colon"),
        pytest.param("restore", "[slug]/file", ("[slug]/file", "[slug]/filex", "s/file", "l/file", "u/file", "g/file"),
                     {"[slug]/filex": " M", "s/file": " M", "l/file": " M", "u/file": " M", "g/file": " M"},
                     id="restore-brackets"),
        pytest.param("clean", ".", (":req/file", "[slug]/file", "other/file"), {}, id="clean-whole-tree"),
    ],
)
def test_clean_restore_literal_paths(repository, literal_env, operation, target, paths, expected):
    g, r = repository.git, repository.repo
    for path in paths:
        repository.write(path, b"original")
    if operation == "restore":
        g.stage(r)
        g.commit(r, "track paths")
        for path in paths:
            repository.write(path, b"edited")
    if hasattr(g, "env"):
        if literal_env is None:
            g.env.pop("GIT_LITERAL_PATHSPECS", None)
        else:
            g.env["GIT_LITERAL_PATHSPECS"] = literal_env
    getattr(g, operation)(r, (target,))
    assert g.status(r) == expected


@pytest.mark.parametrize("literal_env", [None, "1"], ids=["env-absent", "env-on"])
@pytest.mark.parametrize(
    "target, paths, expected",
    [
        pytest.param(":req", (":req/file", ":reqx/file", "req/file", "other/file"), {":req/file"}, id="colon"),
        pytest.param("[slug]", ("[slug]/file", "[slug]x/file", "s", "l/file", "u/file", "g/file"),
                     {"[slug]/file"}, id="brackets"),
    ],
)
def test_patch_literal_paths(repository, literal_env, target, paths, expected):
    g, r = repository.git, repository.repo
    for path in paths:
        repository.write(path, b"original")
    g.stage(r)
    g.commit(r, "track paths")
    for path in paths:
        repository.write(path, b"edited")
    if hasattr(g, "env"):
        if literal_env is None:
            g.env.pop("GIT_LITERAL_PATHSPECS", None)
        else:
            g.env["GIT_LITERAL_PATHSPECS"] = literal_env
    patch = g.patch(r, "HEAD", paths=(target,), literal=True)
    assert {path.decode() for path in re.findall(rb"^diff --git a/(.+) b/", patch, re.MULTILINE)} == expected


@pytest.mark.parametrize("literal_env", [None, "1"], ids=["env-absent", "env-on"])
@pytest.mark.parametrize(
    "operation, target, paths, expected",
    [
        pytest.param("remove_files", ":req", (":req", ":reqx", "req", "other"), {":req": "D "}, id="remove-colon"),
        pytest.param("remove_files", "[slug]", ("[slug]", "[slug]x", "s", "l/file"), {"[slug]": "D "},
                     id="remove-brackets"),
        pytest.param("tree", ":req/file", (":req/file", ":reqx/file", "req/file", "other"), {":req/file"},
                     id="tree-colon"),
        pytest.param("tree", "[slug]", ("[slug]/file", "[slug]x/file", "s", "l/file"), {"[slug]/file"},
                     id="tree-brackets"),
    ],
)
def test_remove_files_tree_literal_paths(repository, literal_env, operation, target, paths, expected):
    g, r = repository.git, repository.repo
    for path in paths:
        repository.write(path, b"original")
    g.stage(r)
    g.commit(r, "track paths")
    if hasattr(g, "env"):
        if literal_env is None:
            g.env.pop("GIT_LITERAL_PATHSPECS", None)
        else:
            g.env["GIT_LITERAL_PATHSPECS"] = literal_env
    if operation == "remove_files":
        g.remove_files(r, (target,))
        assert g.status(r) == expected
    else:
        assert set(g.tree(r, "HEAD", paths=(target,))) == expected
