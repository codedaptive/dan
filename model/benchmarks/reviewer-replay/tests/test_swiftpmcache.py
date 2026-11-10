"""rr.swiftpmcache: a run's network is closed, so SwiftPM resolves third-party packages from a copy-on-write copy of
the machine's SwiftPM repository cache in the run's HOME, and the run's ~/.gitconfig sends each cached package's URL
(with and without .git) to its local copy. The product's own split repos (moot-*) are left out of the copy.

Every test works on a stand-in cache under pytest's tmp_path, never the real ~/Library/Caches/org.swift.swiftpm.
The cases that run cp or git (copying a cache, reading its origin URLs) are in the integration group.
"""
from pathlib import Path

import pytest

from conftest import _integration_only
from rr import swiftpmcache as SPC


def _repo(d: Path, url: str | None) -> Path:
    """A stand-in cached repository at d: a bare-repo-like folder whose `config` names url as remote.origin.url (no
    config at all when url is None)."""
    d.mkdir(parents=True)
    if url is not None:
        (d / "config").write_text(f'[remote "origin"]\n\turl = {url}\n')
    return d


@pytest.fixture
def stand_in_cache(tmp_path):
    """A stand-in repositories folder: one third-party repo, one moot-* repo, a symlink to a repo outside it and a
    plain file. Returns (src, the folder the symlink points at)."""
    src = tmp_path / "repositories"
    nio = _repo(src / "swift-nio-abc", "https://github.com/apple/swift-nio.git")
    (nio / "HEAD").write_text("ref: refs/heads/main\n")
    _repo(src / "moot-core-123", "https://github.com/codedaptive/moot-core.git")
    outside = _repo(tmp_path / "elsewhere" / "linked-xyz", "https://github.com/x/linked.git")
    (src / "linked-xyz").symlink_to(outside, target_is_directory=True)
    (src / "stray").write_text("not a repo\n")
    return src, outside


@_integration_only
def test_copy_takes_third_party_dirs_only(tmp_path, stand_in_cache):
    # Proves only plain third-party folders are copied (content included): no moot-*, no symlink, no plain file.
    src, _outside = stand_in_cache
    dst = tmp_path / "run" / "home" / "swiftpm-cache" / "repositories"
    copied = SPC.copy_repositories(src, dst)
    assert copied == [dst / "swift-nio-abc"]
    assert (dst / "swift-nio-abc" / "HEAD").read_text() == "ref: refs/heads/main\n"
    assert (dst / "swift-nio-abc" / "config").read_text() == (src / "swift-nio-abc" / "config").read_text()
    assert sorted(p.name for p in dst.iterdir()) == ["swift-nio-abc"]


def test_copy_from_missing_src_makes_empty_dst(tmp_path):
    # Proves a machine with no SwiftPM cache gives no copies and still an existing, empty destination.
    dst = tmp_path / "run" / "repositories"
    assert SPC.copy_repositories(tmp_path / "no-such-cache", dst) == []
    assert dst.is_dir() and not any(dst.iterdir())


@_integration_only
def test_gitconfig_text_rewrites_both_url_forms(tmp_path):
    # Proves each cached repo with an origin url gets one [url "file://..."] block with the .git and bare forms, in
    # sorted order, and a repo without a config gets none.
    repos = tmp_path / "repositories"
    nio = _repo(repos / "swift-nio-abc", "https://github.com/apple/swift-nio.git")
    xg = _repo(repos / "xgrammar-def", "https://github.com/mlc-ai/xgrammar")
    _repo(repos / "noconfig-000", None)
    want = (f'[url "file://{nio}"]\n\tinsteadOf = https://github.com/apple/swift-nio.git\n'
            f'\tinsteadOf = https://github.com/apple/swift-nio\n'
            f'[url "file://{xg}"]\n\tinsteadOf = https://github.com/mlc-ai/xgrammar.git\n'
            f'\tinsteadOf = https://github.com/mlc-ai/xgrammar\n')
    assert SPC.gitconfig_text(repos) == want


@_integration_only
@pytest.mark.parametrize("url", [
    '"https://github.com/a/b\\".git"',   # an escaped quote: git reads the url as https://github.com/a/b".git
    "https://github.com/a/b\\n.git",     # an escaped newline: git reads a newline into the url
])
def test_gitconfig_text_refuses_unsafe_url(tmp_path, url):
    # Proves a url that could break out of the generated gitconfig line (a quote or a newline) raises ValueError.
    repos = tmp_path / "repositories"
    _repo(repos / "bad-1", url)
    with pytest.raises(ValueError):
        SPC.gitconfig_text(repos)


def test_gitconfig_text_refuses_path_with_space(tmp_path, monkeypatch):
    # Proves a cached repo whose path holds whitespace raises ValueError rather than emit a broken section header.
    repos = tmp_path / "repositories"
    repo = _repo(repos / "sp ace", "https://github.com/a/b.git")
    monkeypatch.setattr(SPC, "origin_urls", lambda _repos: [(repo, "https://github.com/a/b.git")])
    with pytest.raises(ValueError):
        SPC.gitconfig_text(repos)


@_integration_only
@pytest.mark.parametrize("url", [
    '"https://github.com/a/b.git\\n"',   # a quoted escaped newline at the end: git returns it as a real trailing newline
    '"  https://github.com/a/b.git"',    # leading spaces kept by the quotes
])
def test_gitconfig_text_refuses_url_whitespace_at_the_ends(tmp_path, url):
    # Proves whitespace at either end of the url as git reads it raises ValueError: it is not trimmed into a
    # different url that then gets rewritten.
    repos = tmp_path / "repositories"
    _repo(repos / "bad-1", url)
    with pytest.raises(ValueError):
        SPC.gitconfig_text(repos)


def test_gitconfig_text_refuses_url_with_empty_base(tmp_path, monkeypatch):
    # Proves a url that is just ".git" raises ValueError rather than emit an empty insteadOf, which would rewrite
    # every URL to this one copy. The plain URL needs no git decoding.
    repos = tmp_path / "repositories"
    repo = _repo(repos / "bad-1", ".git")
    monkeypatch.setattr(SPC, "origin_urls", lambda _repos: [(repo, ".git")])
    with pytest.raises(ValueError):
        SPC.gitconfig_text(repos)


@_integration_only
def test_install_writes_gitconfig_for_the_copies(tmp_path, stand_in_cache):
    # Proves install copies into root/home/swiftpm-cache/repositories and writes root/home/.gitconfig for those copies.
    src, _outside = stand_in_cache
    root = tmp_path / "root"
    root.mkdir()
    repos = root / "home" / "swiftpm-cache" / "repositories"
    copied, text = SPC.install(root, src)
    assert copied == [repos / "swift-nio-abc"]
    assert text == SPC.gitconfig_text(repos)
    assert f'[url "file://{repos / "swift-nio-abc"}"]' in text
    assert (root / "home" / ".gitconfig").read_text() == text
