# codechi:test zit
"""One set of repository promises. The pytest runner supplies the repository and working-file editor."""
import re

import pytest

from dan.model.errors import GitError


def _change(repository, name, data, message="next"):
    repository.write(name, data)
    repository.git.stage(repository.repo)
    return repository.git.commit(repository.repo, message)


def test_objects(repository):
    """The adapter uses a private Git repository and separate Git commands to inspect trees, raw blobs and missing objects."""
    g, r = repository.git, repository.repo
    assert g.inside_worktree(r) and not g.inside_worktree(r + "/.git")
    assert g.root(r + "/dir") == r
    assert g.git_dir(r) == g.git_dir(r, common=True) == r + "/.git"
    assert g.git_path(r, "index") == r + "/.git/index"
    assert g.resolve(r, "main^{commit}") == repository.base
    assert g.resolve(r, short=10) == repository.base[:10]
    assert g.resolve(r, short=0) == repository.base[:7]
    assert g.object_type(r, "HEAD") == "commit"
    assert g.object_type(r, "HEAD^{tree}") == "tree"
    assert g.tree(r, "HEAD", recursive=False)["dir"].kind == "tree"
    assert list(g.tree(r, "HEAD", directories=True)) == ["dir"]
    entry = g.tree(r, repository.base)["bytes"]
    assert entry.mode == "100644" and entry.kind == "blob"
    assert g.blob(r, entry.oid) == g.blob(r, "HEAD:bytes") == b"\x00\xff"
    assert g.resolve(r, "HEAD:dir") == g.tree(r, "HEAD", recursive=False)["dir"].oid
    assert list(g.tree(r, "HEAD:dir")) == ["file"]
    for operation in (g.resolve, g.object_type, g.tree, g.blob):
        with pytest.raises(GitError):
            operation(r, "missing")
    with pytest.raises(GitError):
        g.blob(r, "HEAD")
    with pytest.raises(GitError):
        g.root(repository.other)


def test_ref_guards(repository):
    """The adapter uses a private Git repository and separate Git commands to check both outcomes of guarded ref updates."""
    g, r = repository.git, repository.repo
    assert g.valid_branch(r, "zone/a") and not g.valid_branch(r, "bad..name")
    assert g.symbolic_ref(r) == "refs/heads/main"
    assert g.stashes(r) == []
    g.create_branch(r, "zone/a", "HEAD")
    with pytest.raises(GitError):
        g.create_branch(r, "zone/a", "HEAD")
    ref = "refs/heads/zone/a"
    assert g.short_heads(r, "zone/") == ["zone/a"]
    assert g.short_heads(r, "missing/") == []
    assert g.symbolic_ref(r, ref) is None
    tip = _change(repository, "a", b"added")
    g.update_ref(r, ref, tip, expected=repository.base, reason="move")
    for value in (repository.base, None):
        with pytest.raises(GitError):
            g.update_ref(r, ref, value, expected=repository.base)
    assert g.refs(r, ("refs/heads/zone/",)) == {ref: tip}
    g.update_ref(r, ref, None, expected=tip)
    assert ref not in g.refs(r)
    g.update_ref(r, "refs/archive/a", tip, expected="")
    with pytest.raises(GitError):
        g.update_ref(r, "refs/archive/a", repository.base, expected="")
    with pytest.raises(GitError):
        g.delete_branch(r, "main")


def test_history(repository):
    """The adapter uses a private Git repository and separate Git commands to compare the revision walk with commit counts."""
    g, r = repository.git, repository.repo
    a = _change(repository, "a", b"a\n", "topic\n\nWorktree: a")
    b = _change(repository, "b", b"b\n")
    assert g.resolve(r, "HEAD~2") == repository.base
    assert g.is_ancestor(r, a, b) and not g.is_ancestor(r, b, a)
    assert g.merge_bases(r, a, b) == [a]
    assert g.merge_bases(r, a, b, first=True) == [a]
    assert g.independent(r, (a, b, repository.base)) == [b]
    assert g.divergence(r, a, b) == (0, 1)
    assert g.count_since(r, a) == 1
    assert g.count_since(r, b) == 0
    with pytest.raises(GitError):
        g.count_since(r, "missing")
    assert g.touched_paths(r, exclude=(repository.base,)) == ["a", "b"]
    assert g.touched_paths(r, exclude=(repository.base, a)) == ["b"]
    assert g.touched_paths(r, exclude=(b,)) == []
    rows = g.log(r, exclude=(repository.base,), reverse=True, merges=False)
    assert [c.oid for c in rows] == [a, b]
    assert g.tip_time(r) == rows[-1].timestamp
    assert rows[0].message == "topic\n\nWorktree: a\n"
    assert rows[0].trailers == ("Worktree: a",) and rows[0].email == "dan@example.invalid"
    assert rows[0].parents == (repository.base,) and rows[0].author == "Dan"
    assert rows[1].tree == g.resolve(r, "HEAD^{tree}")
    assert g.log(r, grep="Worktree: a") == [rows[0]]
    assert g.log(r, since=rows[1].timestamp + 100) == []
    assert g.log(r, ("HEAD", "missing"), ignore_missing=True, limit=1) == [rows[1]]
    assert g.unmatched_commits(r, a, b) == [b]
    assert "topic" in g.show_commit(r, a) and "+a" in g.show_commit(r, a)
    with pytest.raises(GitError):
        g.is_ancestor(r, "missing", b)
    with pytest.raises(GitError):
        g.log(r, ("missing",))


def test_diff(repository):
    """The adapter uses a private Git repository and separate Git commands to compare changes in the index and working tree."""
    g, r = repository.git, repository.repo
    tip = _change(repository, "dir/file", b"second\n")
    assert g.changed_paths(r, repository.base, tip) == ["dir/file"]
    assert g.changed_paths(r, repository.base, tip, paths=("bytes",)) == []
    assert g.matching_files(r, "^sec", paths=("dir",)) == ["dir/file"]
    assert g.matching_files(r, "^fir", revision=repository.base) == ["dir/file"]
    assert g.matching_files(r, "absent") == []
    row, = g.changes(r, repository.base, tip)
    assert (row.path, row.status) == ("dir/file", "M")
    assert g.blob(r, row.old.oid) == b"first\n" and g.blob(r, row.new.oid) == b"second\n"
    patch = g.patch(r, repository.base, tip, context=0)
    assert b"-first\n+second\n" in patch
    assert g.patch_present(r, tip, patch) and not g.patch_present(r, repository.base, patch)
    assert g.status(r) == {}
    repository.write("bytes", b"\0changed")
    assert b"GIT binary patch" in g.patch(r, tip, binary=True)
    repository.write("new", b"line\n")
    assert b"+line" in g.untracked_patch(r, "new")
    with pytest.raises(GitError):
        g.patch(r, "missing")


def test_moves(repository):
    """The adapter uses a private Git repository and separate Git commands to check paths across a rename."""
    g, r = repository.git, repository.repo
    g.remove_files(r, ("dir/file",))
    tip = _change(repository, "new name", b"first\n")
    row, = g.changes(r, repository.base, tip, detect_moves=True)
    assert (row.source, row.path, row.status) == ("dir/file", "new name", "R100")
    assert g.changed_paths(r, repository.base, tip) == ["dir/file", "new name"]


def test_snapshot(repository):
    """The adapter uses a private Git repository and separate Git commands to verify a snapshot against the original tree."""
    g, r = repository.git, repository.repo
    repository.write("dir/file", b"dirty")
    repository.write("new", b"extra")
    repository.write("bytes", b"updated")
    original = g.write_tree(r)
    tree = g.snapshot_tree(r, tracked_only=True, keep_head=("bytes",))
    assert g.changed_paths(r, original, tree) == ["dir/file"]
    assert g.blob(r, tree + ":dir/file") == b"dirty"
    full = g.snapshot_tree(r)
    assert g.changed_paths(r, original, full) == ["bytes", "dir/file", "new"]
    assert g.write_tree(r) == original and g.resolve(r) == repository.base
    assert g.status(r)["new"] == "??"


def test_index(repository):
    """The adapter uses a private Git repository and separate Git commands to compare staged and unstaged files."""
    g, r = repository.git, repository.repo
    repository.write("dir/file", b"updated")
    repository.write("new\tname", b"new")
    assert g.files(r) == ["bytes", "dir/file"]
    assert g.files(r, paths=(":(icase,literal)BYTES",)) == ["bytes"]
    assert g.files(r, paths=(":(glob)**/file",)) == ["dir/file"]
    assert g.files(r, untracked=True) == ["new\tname"]
    assert g.status(r) == {"dir/file": " M", "new\tname": "??"}
    g.stage(r, tracked_only=True)
    assert g.status(r, untracked="no") == {"dir/file": "M "}
    assert g.changed_paths(r, staged=True) == ["dir/file"]
    g.stage(r)
    tree = g.write_tree(r)
    g.remove_files(r, ("new\tname",), index_only=True)
    g.clean(r, ("new\tname",))
    g.restore(r, ("dir/file",))
    assert g.status(r) == {}
    g.read_tree(r, tree)
    assert g.write_tree(r) == tree
    assert g.status(r)["dir/file"] == "MM"
    g.reset(r)
    g.refresh_index(r)
    assert g.status(r) == {}
    with pytest.raises(GitError):
        g.read_tree(r, "missing")


def test_clean_generated_files(repository):
    g, r = repository.git, repository.repo
    repository.write(".gitignore", b".jin/\nkeep/\n")
    repository.write(".jin/run/cache", b"ignored")
    repository.write("keep/file", b"outside")
    repository.write("dir/output", b"untracked")
    repository.write("only/new", b"staged")
    g.stage(r, ("only/new",))
    g.remove_files(r, ("dir/file",))
    g.restore(r, ("dir", "only"))
    g.clean(r, ("dir", ".jin"))
    repository.write(".gitignore", b"")
    assert g.files(r, untracked=True) == [".gitignore", ".jin/run/cache", "keep/file"]
    repository.write(".gitignore", b".jin/\nkeep/\n")
    g.clean(r, ("dir", ".jin"), include_ignored=True)
    repository.write(".gitignore", b"")
    assert g.status(r) == {".gitignore": "??", "keep/file": "??"}


def test_settings(repository):
    """The adapter uses a private Git repository and separate Git commands to read back the repository configuration."""
    g, r = repository.git, repository.repo
    assert not g.has_remote(r, "backup")
    g.set_config(r, "remote.backup.url", "/mirror")
    assert g.has_remote(r, "backup")
    assert g.config(r, "codeteam.example") is None
    g.set_config(r, "codeteam.example", "some value")
    assert g.settings(r, "^codeteam") == [("codeteam.example", "some value")]
    assert g.config(r, "codeteam.example") == "some value"
    override = ("codeteam.example=other",)
    assert g.config(r, "codeteam.example", overrides=override) == "other"
    assert g.settings(r, "^codeteam", local=False, overrides=override)[-1] == ("codeteam.example", "other")
    g.set_config(r, "codeteam.example", None)
    assert not g.settings(r, "^codeteam")
    repository.write(".gitignore", b"*.tmp\n")
    repository.write(".gitattributes", b"bytes filter=lfs\n")
    repository.write("hide.tmp", b"ignore")
    assert g.ignored(r, "hide.tmp") and not g.ignored(r, "bytes")
    assert g.attribute(r, "bytes", "filter") == "lfs"
    assert "hide.tmp" not in g.files(r, untracked=True)
    assert g.sparse_paths(r) == (".",)
    repository.sparse()
    assert g.sparse_paths(r) == ("dir",)


def test_worktrees(repository):
    """The adapter uses a private Git repository and separate Git commands to inspect linked worktrees and their refs."""
    g, r, path = repository.git, repository.repo, repository.other
    g.add_worktree(r, path, "HEAD", branch="topic")
    assert g.git_dir(path, common=True) == g.git_dir(r) != g.git_dir(path)
    assert g.root(path) == path
    trees = {w.path: w for w in g.worktrees(r)}
    assert trees[path].branch == "refs/heads/topic" and trees[path].head == repository.base
    repository.write("private", b"new", path)
    assert not g.status(r) and g.status(path)
    with pytest.raises(GitError):
        g.remove_worktree(r, path)
    g.remove_worktree(r, path, force=2)
    g.delete_branch(r, "topic")
    g.add_worktree(r, path, repository.base, detached=True)
    assert g.symbolic_ref(path) is None
    g.remove_worktree(r, path)
    g.prune_worktrees(r)
    assert [w.path for w in g.worktrees(r)] == [r]
    with pytest.raises(GitError):
        g.remove_worktree(r, path)


def _fork(repository, conflict=False):
    g, r = repository.git, repository.repo
    g.create_branch(r, "side", "HEAD")
    left = _change(repository, "a", b"left\n")
    g.checkout(r, "side")
    right = _change(repository, "a" if conflict else "b", b"right\n")
    g.checkout(r, "main")
    return left, right


def test_merge(repository):
    """The adapter uses a private Git repository and separate Git commands to verify merge parents and resulting files."""
    g, r = repository.git, repository.repo
    left, right = _fork(repository)
    assert g.merge_bases(r, left, right) == [repository.base]
    assert g.divergence(r, left, right) == (1, 1)
    assert g.refs(r, ("refs/heads/",), merged="HEAD") == {"refs/heads/main": left}
    tree, conflicts = g.merge_preview(r, left, right)
    assert not conflicts and "b" in g.tree(r, tree)
    merge = g.commit_tree(r, tree, (left, right), "preview")
    assert g.resolve(r, merge + "^2") == right
    assert not g.merge_edits(r, merge)
    assert g.resolve(r) == left
    with pytest.raises(GitError):
        g.merge(r, right, ff_only=True)
    g.merge(r, "side")
    assert g.resolve(r, "HEAD^{tree}") == tree
    assert g.log(r, merges=True)[0].parents == (left, right)
    assert [c.oid for c in g.log(r, first_parent=True)][1:] == [left, repository.base]
    g.checkout(r, "side")
    g.merge(r, "main", ff_only=True)
    assert g.resolve(r) == g.resolve(r, "main")


def test_disjoint_edits(repository):
    """The adapter uses a private Git repository and separate Git commands to combine independent commits."""
    g, r = repository.git, repository.repo
    _change(repository, "shared", b"a\nb\nc\nd\ne\n")
    g.create_branch(r, "side", "HEAD")
    left = _change(repository, "shared", b"A\nb\nc\nd\ne\n")
    g.checkout(r, "side")
    right = _change(repository, "shared", b"a\nb\nc\nd\nE\n")
    tree, conflicts = g.merge_preview(r, left, right)
    assert conflicts == [] and g.blob(r, tree + ":shared") == b"A\nb\nc\nd\nE\n"
    merged = g.commit_tree(r, tree, (left, right), "both")
    assert g.merge_edits(r, merged) == ["shared"]


def test_conflict(repository):
    """The adapter uses a private Git repository and separate Git commands to create and inspect an unresolved merge."""
    g, r = repository.git, repository.repo
    left, right = _fork(repository, True)
    assert g.merge_preview(r, left, right) == (None, ["a"])
    with pytest.raises(GitError):
        g.merge(r, right)
    assert g.conflicts(r) == ["a"] and g.resolve(r, "MERGE_HEAD") == right
    with pytest.raises(GitError):
        g.write_tree(r)
    g.abort(r, "merge")
    assert g.conflicts(r) == [] and g.resolve(r) == left and not g.status(r)
    with pytest.raises(GitError):
        g.abort(r, "merge")


def test_replay(repository):
    """The adapter uses a private Git repository and separate Git commands to replay changes across divergent branches."""
    g, r = repository.git, repository.repo
    left, right = _fork(repository)
    g.pick(r, right)
    assert g.changed_paths(r, staged=True) == ["b"]
    picked = g.commit(r, "pick")
    assert g.unmatched_commits(r, right, picked) == [left]
    g.revert(r, picked)
    assert g.resolve(r, "HEAD^{tree}") == g.resolve(r, left + "^{tree}")
    g.commit(r, "new message", amend=True)
    assert g.log(r, limit=1)[0].message == "new message\n"
    with pytest.raises(GitError):
        g.commit(r, "empty")
    g.reset(r, left)
    g.merge(r, right, squash=True)
    assert g.resolve(r) == left and g.changed_paths(r, staged=True) == ["b"]
    g.reset(r, keep_local=True)
    assert g.status(r) == {}


def test_bad_revisions(repository):
    """The adapter uses a private Git repository and separate Git commands to check rejection of invalid revisions."""
    g, r = repository.git, repository.repo
    for operation in (g.checkout, g.reset, g.pick, g.revert, g.merge, g.show_commit, g.merge_edits):
        with pytest.raises(GitError):
            operation(r, "missing")
        assert g.resolve(r) == repository.base
    for operation in (g.merge_bases, g.merge_preview, g.changes, g.changed_paths, g.divergence, g.unmatched_commits):
        with pytest.raises(GitError):
            operation(r, "HEAD", "missing")
    with pytest.raises(GitError):
        g.commit_tree(r, "missing", (repository.base,), "bad tree")
    with pytest.raises(GitError):
        g.add_worktree(r, repository.other, "missing")
    assert len(g.worktrees(r)) == 1


def test_check_clone(repository):
    """The adapter uses a private Git repository and separate Git commands to create and inspect a separate local clone."""
    g, r, clone = repository.git, repository.repo, repository.other
    g.clone_for_checks(r, clone)
    assert g.remotes(clone) == {"origin": r}
    assert g.remote_refs(clone, "origin", ("refs/heads/*",)) == {"refs/heads/main": repository.base}
    g.drop_origin_refs(clone)
    assert not g.refs(clone, ("refs/remotes/origin/",))
    tip = _change(repository, "check", b"next")
    g.fetch_branch(clone, "main")
    assert g.resolve(clone, "refs/remotes/origin/main") == tip
    ref = "refs/codeteam/check/test"
    g.push_ref(r, clone, ref, tip, force=True, validation=True)
    assert g.remote_refs(r, clone, (ref,)) == {ref: tip}
    g.push_ref(r, clone, ref, None)
    assert not g.remote_refs(r, clone, (ref,))
    with pytest.raises(GitError):
        g.fetch_branch(clone, "absent")


def test_patrol_history_reads(repository, history_calls):
    """The adapter uses a private Git repository and separate Git commands to count history queries."""
    g, r = repository.git, repository.repo
    assert g.count_since(r, repository.base) == 0
    assert g.tip_time(r) > 0
    if history_calls is not None:
        assert history_calls == [
            (r, ["git", "rev-list", "--count", f"{repository.base}..HEAD"]),
            (r, ["git", "log", "-1", "--format=%ct"]),
        ]


def test_literal_files(repository):
    """The adapter lists the tracked files under each path as written when literal, and reads short pathspec magic otherwise."""
    g, r = repository.git, repository.repo
    for name in ("[slug]/target/x", ":abc/target/y", "abc/target/z", "s/target/w"):
        repository.write(name, b"tracked")
    g.stage(r)
    assert g.files(r, paths=("[slug]/target", ":abc/target"), literal=True) == [":abc/target/y", "[slug]/target/x"]
    assert g.files(r, paths=(":abc/target",)) == ["abc/target/z"]
    assert g.files(r, paths=(":!abc", ":^s")) == [":abc/target/y", "[slug]/target/x", "bytes", "dir/file"]


def test_unborn_snapshot(empty_repository):
    """The adapter uses a private Git repository and separate Git commands to inspect a repository before its first commit."""
    g, r = empty_repository.git, empty_repository.repo
    empty_repository.write("untracked", b"ignore")
    assert g.snapshot_tree(r, tracked_only=True, keep_head=(":(glob)**/Package.resolved",)) == g.write_tree(r)


def test_hook_config_and_tracked_names(repository):
    """The adapter uses a private Git repository and separate Git commands to verify tracked paths and configuration."""
    g, r = repository.git, repository.repo
    assert g.tracks_top(r, "DiR")
    assert g.tracks_top(r, "BYTES")
    assert not g.tracks_top(r, "d*")
    env = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
    query = ("--get", "alias.zz")
    assert g.query_config(r, (), query, env).returncode == 1
    g.set_config(r, "alias.zz", "status")
    assert g.query_config(r, (), query, env).text() == "status\n"
    override = g.query_config(r, ("-c", "alias.zz=log"), query, env)
    assert override.returncode == 0 and override.text() == "log\n"
    alias = g.query_config(r, ("--config-env=alias.zz=ACTION",), query, dict(env, ACTION="commit"))
    assert alias.returncode == 0 and alias.text() == "commit\n"


def test_verified_commit(repository):
    """The adapter uses a private Git repository and separate Git commands to distinguish commits from other object types."""
    git, repo = repository.git, repository.repo
    assert git.verified_commit(repo, "HEAD") == repository.base
    assert git.verified_commit(repo, "missing-revision") == ""
    assert git.verified_commit(repo, "HEAD^{tree}") == ""


def test_history_reads(repository):
    """The adapter uses a private Git repository and separate Git commands to compare history queries across revisions."""
    g, r, base = repository.git, repository.repo, repository.base
    message = "work\n\nWuji-Change-Id: klmn\nWuji-Request: request\nWuji-Request: next"
    tip = _change(repository, "dir/file", b"second\n", message)
    assert g.current_branch(r) == "main"
    assert g.revision(r, "HEAD^{commit}", verify=True, quiet=True) == tip
    assert g.parent_and_base(r, tip, base) == (base, base)
    assert g.ahead(r, base, tip) and not g.ahead(r, tip, base)
    assert g.tree_names(r, tip) == ["bytes", "dir/file"]
    assert g.tree_names(r, tip, directories=("absent", "dir")) == ["dir"]
    assert "+second" in g.diff_text(r, base, tip)
    assert g.request_trailers(r, f"{base}..{tip}") == ["request\nnext"]
    assert g.trailer(r, tip, "Wuji-Request") == "request\nnext"
    ref = "refs/wuji/request-squash/a/request"
    assert not g.squash_refs(r) and g.ref_change(r, ref) == ""
    g.update_ref(r, ref, tip)
    assert g.squash_refs(r) == [(ref, tip, "klmn")]
    assert g.ref_change(r, ref) == g.trailer(r, tip, "Wuji-Change-Id") == "klmn"
    assert g.ref_message(r, ref) == message + "\n\n"


def test_checkout_name(repository, history_calls):
    git, root, linked = repository.git, repository.repo, repository.other
    git.add_worktree(root, linked, "HEAD", detached=True)
    for url, expected in [(None, "repo"), ("git@host:org/kit.git", "kit"), ("https://host/org/core.git/", "core")]:
        if url:
            git.set_config(root, "remote.origin.url", url)
        if history_calls is not None:
            history_calls.clear()
        assert git.checkout_name(root) == git.checkout_name(linked) == expected
        assert not history_calls


@pytest.mark.parametrize("repository", ["adapter"], indirect=True)
def test_guarded_git_environment(repository, tmp_path, monkeypatch):
    from dan.adapters.files import LocalFiles
    from dan.adapters.git import GitAdapter

    env = dict(repository.git.env, GIT_GLOB_PATHSPECS="1", GIT_DIR=str(tmp_path / "bogus"))
    env.pop("GIT_LITERAL_PATHSPECS", None)
    proc = repository.git.proc
    run = proc.run
    calls = []

    def record(argv, **kwargs):
        calls.append((argv, kwargs["env"]))
        return run(argv, **kwargs)

    monkeypatch.setattr(proc, "run", record)
    git = GitAdapter(proc, LocalFiles(), env=env, guarded=True)
    assert git.inside_worktree(repository.repo)
    (argv, actual_env), = calls
    assert actual_env["GIT_LITERAL_PATHSPECS"] == "1"
    assert actual_env["GIT_CEILING_DIRECTORIES"] == str(tmp_path.absolute())
    assert "GIT_GLOB_PATHSPECS" not in actual_env
    assert "GIT_DIR" not in actual_env
    assert "--no-optional-locks" in argv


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


@pytest.mark.parametrize("literal_env", [None, "1"], ids=["env-absent", "env-on"])
@pytest.mark.parametrize(
    "target, tracked, untracked, tracked_only, expected",
    [
        pytest.param(":req", (":req", ":reqx", "req", "other"), (), False,
                     {":req": "M ", ":reqx": " M", "req": " M", "other": " M"}, id="stage-colon"),
        pytest.param("[slug]", ("[slug]", "[slug]x", "s", "l/file"), (), False,
                     {"[slug]": "M ", "[slug]x": " M", "s": " M", "l/file": " M"}, id="stage-brackets"),
        pytest.param(":req", (":req/a", ":reqx/a", "req/a"), (":req/b",), True,
                     {":req/a": "M ", ":req/b": "??", ":reqx/a": " M", "req/a": " M"}, id="stage-tracked-only"),
    ],
)
def test_stage_literal_paths(repository, literal_env, target, tracked, untracked, tracked_only, expected):
    g, r = repository.git, repository.repo
    for path in tracked:
        repository.write(path, b"original")
    g.stage(r)
    g.commit(r, "track paths")
    for path in tracked + untracked:
        repository.write(path, b"edited")
    if hasattr(g, "env"):
        if literal_env is None:
            g.env.pop("GIT_LITERAL_PATHSPECS", None)
        else:
            g.env["GIT_LITERAL_PATHSPECS"] = literal_env
    g.stage(r, (target,), tracked_only=tracked_only)
    assert g.status(r) == expected
