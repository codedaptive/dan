# codechi:test zut
import pytest

from dan.model.errors import GitError
from dan.testing.zone import fake_tree
from dan.zone.cmd_clean_build import cmd_clean_build


@pytest.mark.parametrize("case", [
    "nested-untracked", "tracked", "tracked-other-case", "root-refusal", "listing-refusal",
    "nested-match", "skip-git-and-links", "no-matches", "other-names",
])
def test_cmd_clean_build(zone_ports, capsys, case):
    p = zone_ports
    root = p.cwd / "repo"
    p.files.ensure_folder(root)
    p.cwd = root / "working"
    p.files.ensure_folder(p.cwd)

    class Git:
        def __init__(self):
            self.seen = []

        def root(self, cwd):
            if case == "root-refusal":
                raise GitError("  no checkout  ")
            return str(root)

        def files(self, repo, *, untracked=False, paths=()):
            self.seen.extend(paths)
            rel = paths[0].removeprefix(":(icase,literal)")
            if case == "listing-refusal" and rel == "b/target":
                raise GitError("index unavailable")
            tracked = {"tracked": ["crates/x/target/keep.txt"],
                       "tracked-other-case": ["crates/x/Target/keep.txt"]}.get(case, [])
            return [path for path in tracked if path.lower() == rel.lower()
                    or path.lower().startswith(rel.lower() + "/")]

    p.git = Git()
    content = {
        "nested-untracked": {"crates/x/target/a": "abc", "crates/x/target/sub/b": "defg"},
        "tracked": {"crates/x/target/keep.txt": "source", "crates/x/target/target/inner": "nested"},
        "tracked-other-case": {"crates/x/target/keep.txt": "source"},
        "root-refusal": {"target/a": "abc"},
        "listing-refusal": {"a/target/a": "abc", "b/target/b": "defg"},
        "nested-match": {"target/a": "abc", "target/target/b": "defg"},
        "skip-git-and-links": {".git/target/a": "git", "checkout/.git/config": "git", "checkout/target/a": "nested"},
        "no-matches": {"not-target/a": "abc"},
        "other-names": {"node_modules/a": "abc", "pkg/__pycache__/b": "defg"},
    }[case]
    fake_tree(p.files, root, content)
    if case == "skip-git-and-links":
        fake_tree(p.files, root.parent / "external", {"target/a": "outside"})
        p.files.symlink(root / "linked", root.parent / "external")
        p.files.symlink(root / "target", root.parent / "external/target")

    result = cmd_clean_build([], ports=p)
    output = capsys.readouterr()
    expected = {
        "nested-untracked": (0, "clean-build: 7 bytes freed\n", "", [":(icase,literal)crates/x/target"]),
        "tracked": (0, "kept crates/x/target: 1 tracked files\nclean-build: 0 bytes freed\n", "", [":(icase,literal)crates/x/target"]),
        "tracked-other-case": (0, "kept crates/x/target: 1 tracked files\nclean-build: 0 bytes freed\n", "", [":(icase,literal)crates/x/target"]),
        "root-refusal": (1, "", "clean-build: refused, nothing removed: no checkout\n", []),
        "listing-refusal": (1, "", "clean-build: refused, nothing removed: git cannot list the tracked files of b/target\n", [":(icase,literal)b/target"]),
        "nested-match": (0, "clean-build: 7 bytes freed\n", "", [":(icase,literal)target"]),
        "skip-git-and-links": (0, "clean-build: 0 bytes freed\n", "", []),
        "no-matches": (0, "clean-build: 0 bytes freed\n", "", []),
        "other-names": (0, "clean-build: 7 bytes freed\n", "", [":(icase,literal)node_modules", ":(icase,literal)pkg/__pycache__"]),
    }[case]
    seen = sorted(p.git.seen)
    if case == "listing-refusal" and ":(icase,literal)a/target" in seen:
        seen.remove(":(icase,literal)a/target")
    assert (result, output.out, output.err, seen) == expected
    if case in ("nested-untracked", "nested-match", "other-names"):
        removed = {"nested-untracked": ["crates/x/target"], "nested-match": ["target"],
                   "other-names": ["node_modules", "pkg/__pycache__"]}[case]
        for name in removed:
            assert not p.files.exists(root / name)
    else:
        for name, text in content.items():
            assert p.files.read_text(root / name) == text
    if case == "skip-git-and-links":
        assert p.files.is_link(root / "linked")
        assert p.files.is_link(root / "target")
        assert p.files.read_text(root.parent / "external/target/a") == "outside"
