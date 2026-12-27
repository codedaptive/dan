# codechi:test zut
"""Unscoped file reach through the shared interface and in-memory Git history."""
import json

import pytest

from dan.integration.crate_folders import crate_folders
from dan.integration.reach_answer import reach_answer
from dan.paths.fault_log import fault_log_path


@pytest.fixture
def unscoped_case(tmp_path, worktree_history):
    repo = str(tmp_path)
    files, git = worktree_history.files, worktree_history.git
    worktree_history.clock = files.clock
    worktree_history.home = tmp_path / "home"
    git.init(repo)

    def lock(a_deps, c_deps):
        entry = '[[package]]\nname = "{}"\nversion = "1.0.0"\ndependencies = [{}]\n'
        return "version = 3\n\n" + "\n".join(
            entry.format(n, ", ".join(f'"{d}"' for d in deps))
            for n, deps in (("a", a_deps), ("b", ["a"]), ("c", c_deps), ("d", []))
        )

    def owners(folder):
        return {"crates/a": {"za"}, "crates/b": {"zb"}, "crates/e": {"ze"}}.get(folder, set())

    files.write(tmp_path / "Cargo.toml", '[workspace]\nmembers = ["crates/*"]\n')
    for name in "abcd":
        folder = tmp_path / "crates" / name
        files.ensure_folder(folder)
        files.write(folder / "Cargo.toml", f'[package]\nname = "{name}"\nversion = "1.0.0"\n')
    first = worktree_history.commit(repo, "Cargo.lock", lock([], []))
    second = worktree_history.commit(repo, "Cargo.lock", lock(["d"], []))
    mixed = worktree_history.commit(
        repo, "Cargo.lock", lock(["d"], []) + '\n[[package]]\nname = "ghost"\nversion = "1.0.0"\n')
    tip = worktree_history.commit(repo, "Cargo.lock", lock(["d"], ["d"]))
    unplaced = worktree_history.commit(
        repo, "Cargo.lock", lock(["d"], ["d"]) + '\n[[package]]\nname = "ghost"\nversion = "1.0.0"\n')
    files.ensure_folder(tmp_path / "no-workspace")
    nested = worktree_history.commit(repo, "no-workspace/Cargo.lock", lock([], []))
    invalid = worktree_history.commit(repo, "Cargo.lock", "not valid toml = [")
    added = worktree_history.commit(repo, "crates/f/Cargo.toml", '[package]\nname = "f"\nversion = "1.0.0"\n')
    git.remove_files(repo, ("crates/f/Cargo.toml",))
    deleted = git.commit(repo, "remove crate f")
    workspace_added = worktree_history.commit(
        repo, "crates/g/Cargo.toml", '[workspace]\nmembers = []\n[package]\nname = "g"\nversion = "1.0.0"\n')
    owned = worktree_history.commit(repo, "crates/a/Cargo.toml", '[package]\nname = "a"\nversion = "1.0.0"\n')
    git.remove_files(repo, ("crates/a/Cargo.toml",))
    owned_deleted = git.commit(repo, "remove crate a")
    root = worktree_history.commit(repo, "Cargo.toml", '[package]\nname = "root"\nversion = "1.0.0"\n')
    git.remove_files(repo, ("Cargo.toml",))
    root_deleted = git.commit(repo, "remove root manifest")
    refs = {"first": first, "second": second, "mixed": mixed, "tip": tip, "unplaced": unplaced, "nested": nested, "invalid": invalid,
            "added": added, "deleted": deleted, "workspace_added": workspace_added, "owned": owned,
            "owned_deleted": owned_deleted, "root": root, "root_deleted": root_deleted, None: None}

    def query(path, base, current, workspace):
        git.checkout(repo, refs[current], detached=True)
        base_ref = refs[base]
        if path == "Cargo.lock" and workspace is not None:
            folder_name, package_name = workspace
            folder = tmp_path / "crates" / folder_name
            files.ensure_folder(folder)
            files.write(folder / "Cargo.toml", f'[package]\nname = "{package_name}"\nversion = "1.0.0"\n')
            workspace = None
        if workspace is not None:
            before, after, a, b = workspace[:4]
            if len(workspace) > 4 and workspace[4] is not None:
                folder = tmp_path / "crates" / "e"
                files.ensure_folder(folder)
                files.write(folder / "Cargo.toml", f'[package]\nname = "{workspace[4]}"\nversion = "1.0.0"\n' + workspace[5])
            root = ('[package]\nname = "root"\nversion = "1.0.0"\n' if len(workspace) > 4 and workspace[4] is None
                    else '[workspace]\nmembers = ["crates/*"]\n')
            base_ref = worktree_history.commit(repo, "Cargo.toml", root + before)
            worktree_history.commit(repo, "Cargo.toml", root + after)
            files.write(tmp_path / "Cargo.toml", root + after)
            for name, extra in (("a", a), ("b", b)):
                member = tmp_path / "crates" / name / "Cargo.toml"
                files.write(member, files.read_text(member) + extra)
        answer = reach_answer(tmp_path, path, base_ref, (".md",), owners, ports=worktree_history)
        log = fault_log_path(worktree_history.home)
        faults = [json.loads(line) for line in files.read_text(log).splitlines()] if files.exists(log) else []
        return answer, [(fault["tool"], fault["reason"], fault["folder"]) for fault in faults]

    return query


@pytest.mark.parametrize("path,base,current,workspace,expected,expected_faults", [
    ("docs/lanes/tools.md", "first", "tip", None, (set(), None), []),
    ("Makefile", "first", "tip", None, (set(), None), []),
    ("Cargo.lock", None, "tip", None, (None, "no-base"), []),
    ("Cargo.lock", "first", "second", None, ({"za"}, None), []),
    ("Cargo.lock", "first", "mixed", None, ({"za"}, "unplaced-package:ghost"), []),
    ("Cargo.lock", "second", "tip", None, (None, "unowned-folder"), []),
    ("no-workspace/Cargo.lock", "tip", "nested", None, (None, "missing-at-base"), []),
    ("no-workspace/Cargo.lock", "nested", "tip", None, (None, "missing-at-head"), []),
    ("no-workspace/Cargo.lock", "nested", "nested", None, (None, "no-workspace-manifest"), []),
    ("Cargo.lock", "tip", "invalid", None, (None, "unreadable-lock"), []),
    ("Cargo.lock", "tip", "unplaced", None, (None, "unplaced-package:ghost"), []),
    ("crates/f/Cargo.toml", "invalid", "added", None, (set(), None), []),
    ("crates/f/Cargo.toml", "added", "deleted", None, (set(), None), []),
    ("crates/g/Cargo.toml", "deleted", "workspace_added", None, (None, "missing-at-base"), []),
    ("crates/a/Cargo.toml", "owned", "owned_deleted", None, (None, "missing-at-head"), []),
    ("Cargo.toml", "root", "root_deleted", None, (None, "missing-at-head"), []),
    ("Cargo.toml", "tip", "tip", (
        '\n[workspace.dependencies]\nserde = "1.0.1"\n',
        '\n[workspace.dependencies]\nserde = "1.0.2"\n',
        '\n[dependencies]\nserde = { workspace = true }\n', ''), ({"za"}, None), []),
    ("Cargo.toml", "tip", "tip", (
        '\n[workspace.package]\nedition = "2021"\nlicense = "MIT"\n',
        '\n[workspace.package]\nedition = "2024"\nlicense = "MIT"\n',
        'license.workspace = true\n', 'edition.workspace = true\n'), ({"zb"}, None), []),
    ("Cargo.toml", "tip", "tip", (
        '\n[profile.release]\nlto = false\n', '\n[profile.release]\nlto = true\n', '', ''),
        (None, "unplaced-table:profile.release"), []),
    pytest.param("Cargo.toml", "tip", "tip", (
        '\n[profile.release]\nlto = false\n', '\n[profile.release]\nlto = true\n', '', '', None),
        (set(), None), [], id="no-workspace-unplaced-table"),
    ("Cargo.toml", "tip", "tip", (
        '\n[profile.release]\nlto = false\n[patch.crates-io]\nfoo = "1"\n'
        '[badges.x]\nvalue = "1"\n[lints.rust]\nunsafe_code = "warn"\n[replace.x]\nversion = "1"\n',
        '\n[profile.release]\nlto = true\n[patch.crates-io]\nfoo = "2"\n'
        '[badges.x]\nvalue = "2"\n[lints.rust]\nunsafe_code = "deny"\n[replace.x]\nversion = "2"\n', '', ''),
        (None, "unplaced-table:badges.x,lints.rust,patch.crates-io,profile.release,replace.x"),
        []),
    ("Cargo.toml", "tip", "tip", (
        '\n[workspace.dependencies]\nserde = "1.0.1"\n[profile.release]\nlto = false\n',
        '\n[workspace.dependencies]\nserde = "1.0.2"\n[profile.release]\nlto = true\n',
        '\n[dependencies]\nserde.workspace = true\n',
        '\n[dev-dependencies]\nserde.workspace = true\n'),
        ({"za", "zb"}, "unplaced-table:profile.release"),
        []),
    ("Cargo.toml", "tip", "tip", (
        '\n[package]\nname = "root"\nversion = "1.0.0"\n[dependencies]\nserde.workspace = true\n'
        '[workspace.dependencies]\nserde = "1.0.1"\n[profile.release]\nlto = false\n',
        '\n[package]\nname = "root"\nversion = "1.0.0"\n[dependencies]\nserde.workspace = true\n'
        '[workspace.dependencies]\nserde = "1.0.2"\n[profile.release]\nlto = true\n',
        '\n[dependencies]\nserde.workspace = true\n', ''),
        ({"za"}, "unowned-folder; unplaced-table:profile.release"),
        []),
    ("Cargo.toml", "tip", "tip", (
        '\n[workspace.dependencies]\nanyhow = "1.0.80"\n',
        '\n[workspace.dependencies]\nanyhow = "=1.0.86"\n',
        '\n[dependencies]\nanyhow.workspace = true\n',
        '\n[dev-dependencies]\nanyhow = { workspace = true, features = ["std"] }\n'), ({"za", "zb"}, None), []),
    ("Cargo.toml", "tip", "tip", ('', '\nbroken = [', '', ''), (None, "unreadable-manifest"), []),
    ("Cargo.toml", "tip", "tip", (
        '\n[workspace.dependencies]\nserde = "1.0.1"\n',
        '\n[workspace.dependencies]\nserde = "1.0.2"\n',
        '\n[dependencies]\nserde.workspace = true\n', '', 'a',
        '\n[dependencies]\nserde = { workspace = true }\n'), ({"za", "ze"}, None), []),
    ("Cargo.lock", "first", "second", ("e", "a"), ({"za", "ze"}, None), []),
    ("Cargo.lock", "first", "second", ("e", "e"), ({"za"}, None), []),
    ("Cargo.lock", "first", "second", ("h", "a"), ({"za"}, "unowned-folder"), []),
], ids=["document", "other-file-no-kit", "no-base", "owned-crate", "placed-and-unplaced", "unowned-crate",
        "missing-at-base", "missing-at-head", "no-workspace-manifest", "unreadable-lock", "unplaced-lock-package",
        "new-crate-outside-zones-added", "new-crate-outside-zones-deleted",
        "new-workspace-crate-outside-zones", "owned-crate-manifest-deleted", "root-manifest-missing",
        "deps-entry-changed", "package-field-changed", "profile-release-unplaced", None, "unplaced-sorted-join",
        "mixed-deps-and-profile", "root-package-unplaced-sibling-placed", "dd714f12-pin", "unreadable-manifest",
        "duplicate-name-both-folders", "tuple-lock-both-owned", "str-lock-unchanged", "tuple-lock-one-unowned"])
def test_reach_answer(path, base, current, workspace, expected, expected_faults, unscoped_case):
    answer, faults = unscoped_case(path, base, current, workspace)
    assert answer == expected
    assert faults == expected_faults


@pytest.mark.parametrize("case,expected", [
    pytest.param("nested-lock", (["rust/crates/a"], None), id="nested-lock"),
    pytest.param("long-component", (["a" * 256 + "/crates/a"], None), id="long-component"),
    pytest.param("long-path", (["/".join(["x" * 200] * 5 + ["y" * 14, "crates", "a"])], None), id="long-path"),
    pytest.param("313-path", (["/".join(["b" * 100, "c" * 100, "d" * 100, "crates", "a"])], None), id="313-path"),
    pytest.param("unreadable-base", (None, "unreadable-at-base"), id="unreadable-base"),
    pytest.param("no-base", (None, "no-base"), id="no-base"),
    pytest.param("root-package", (["crates/a"], "unowned-folder"), id="root-package-placed-sibling"),
    pytest.param("root-lock", (["crates/a"], "unowned-folder"), id="root-lock-placed-sibling"),
    pytest.param("nested-root-package", (["rust", "rust/crates/a"], None), id="nested-root-package"),
])
def test_crate_folders(case, expected, tmp_path, worktree_history):
    repo = str(tmp_path)
    files, git = worktree_history.files, worktree_history.git
    git.init(repo)
    if case in ("root-package", "root-lock", "nested-root-package"):
        workspace = tmp_path / "rust" if case == "nested-root-package" else tmp_path
        files.ensure_folder(workspace / "crates" / "a")
        files.write(workspace / "crates" / "a" / "Cargo.toml",
                    '[package]\nname = "a"\nversion = "1.0.0"\n[dependencies]\nserde.workspace = true\n')
        root = ('[package]\nname = "root"\nversion = "1.0.0"\n[dependencies]\nserde.workspace = true\n'
                '[workspace]\nmembers = ["crates/a"]\n[workspace.dependencies]\nserde = "{}"\n')
        files.write(workspace / "Cargo.toml", root.format("1.0.2"))
        if case == "root-package":
            path = "Cargo.toml"
            base = worktree_history.commit(repo, path, root.format("1.0.1"))
            worktree_history.commit(repo, path, root.format("1.0.2"))
        else:
            path = "rust/Cargo.lock" if case == "nested-root-package" else "Cargo.lock"
            lock = ('[[package]]\nname = "root"\nversion = "{}"\n'
                    '[[package]]\nname = "a"\nversion = "{}"\n')
            base = worktree_history.commit(repo, path, lock.format("1.0.0", "1.0.0"))
            worktree_history.commit(repo, path, lock.format("1.0.1", "1.0.1"))
    else:
        entry = '[[package]]\nname = "{}"\nversion = "1.0.0"\ndependencies = [{}]\n'

        def lock(a_deps):
            return "version = 3\n\n" + entry.format("a", a_deps) + entry.format("b", "")
        prefix = {
            "long-component": "a" * 256,
            "long-path": "/".join(["x" * 200] * 5 + ["y" * 14]),
            "313-path": "/".join(["b" * 100, "c" * 100, "d" * 100]),
        }.get(case, "rust")
        workspace = tmp_path / prefix
        files.ensure_folder(workspace)
        files.write(workspace / "Cargo.toml", '[workspace]\nmembers = ["crates/*"]\n')
        for name in "ab":
            folder = workspace / "crates" / name
            files.ensure_folder(folder)
            files.write(folder / "Cargo.toml", f'[package]\nname = "{name}"\nversion = "1.0.0"\n')
        path = f"{prefix}/Cargo.lock"
        base = worktree_history.commit(repo, path, lock(""))
        worktree_history.commit(repo, path, lock('"b"'))
        if case == "no-base":
            base = None
        if case == "unreadable-base":
            base = "0" * 40
    assert crate_folders(tmp_path, path, base, ports=worktree_history) == expected
