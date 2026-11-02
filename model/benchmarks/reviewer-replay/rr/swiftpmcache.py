"""The SwiftPM repository cache a run resolves packages from.

The run's network is closed (rr/sandbox.py layer 2), so SwiftPM resolves third-party packages from a copy of the
machine's repository cache (~/Library/Caches/org.swift.swiftpm/repositories) in the run's HOME: the swift shim
(rr/swiftshim.py) passes `--cache-path "$HOME/swiftpm-cache"`. SwiftPM still fetches from each package's URL even
when its cache holds the repository, so the run's own ~/.gitconfig sends every cached URL, with and without .git,
to its local copy.

The product's own split repos (moot-*) are left out of the copy: they can hold commits later than the case.
Selection is by folder name, as round 1's copy (Designer-Model's live run.py) does; a case whose Package.swift
depends on a moot-* URL therefore cannot resolve offline (README.md "Run boundary", "Not covered"). A product repo
cached under another folder name is copied; step 10's scan of the run root is what reads it. Designer-Model's run.py
(round 1's copy since 04:14) skips home/swiftpm-cache in this scan; this harness scans it.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from . import gitsafe
from . import setup as S

CP = "/bin/cp"
# The product's own split repos in the SwiftPM cache (folder names are <repo>-<hash>).
EXCLUDED_PREFIX = "moot-"
# Where the copy goes, under the run's HOME; the swift shim's --cache-path names the same folder.
CACHE_DIR = "swiftpm-cache"
REPOS_DIR = "repositories"


def _is_repo_dir(p: Path) -> bool:
    """A cached repository folder: a real folder, not a symlink. A top-level symlinked entry is skipped because
    cp -R keeps a symlink as a link (it does not follow it), so its copy would be a link back into Bob's cache or
    wherever it points (outside the run, and unreadable under the run's sandbox profile), and because the moot-*
    filter goes by folder name, so a link under another name could lead to a product repo. Symlinks nested inside a
    copied repository are copied as links, as round 1's copy does."""
    return p.is_dir() and not p.is_symlink()


def _entries(src: Path) -> list[Path]:
    """The entries of `src`, sorted; none when `src` is not a folder (a machine with no SwiftPM cache)."""
    src = Path(src)
    return sorted(src.iterdir()) if src.is_dir() else []


def left_out(src) -> list[str]:
    """The names of the moot-* repository folders in `src` that copy_repositories leaves out, sorted."""
    return [p.name for p in _entries(src) if _is_repo_dir(p) and p.name.startswith(EXCLUDED_PREFIX)]


def copy_repositories(src, dst) -> list[Path]:
    """Copy each third-party repository folder of `src` into `dst` (made here, with its parents; FileExistsError
    from mkdir when `dst` exists) and return the copies, sorted. Taken: real folders whose name does not start with
    moot-; symlinks, plain files and moot-* folders are skipped. A missing `src` gives an empty `dst` and no copies.

    `cp -Rc` clones each file (APFS clonefile): the cache is gigabytes and a run only reads most of it.
    S.SetupError with cp's stderr when a copy fails."""
    dst = Path(dst)
    dst.mkdir(parents=True)
    copied: list[Path] = []
    for entry in _entries(src):
        if not _is_repo_dir(entry) or entry.name.startswith(EXCLUDED_PREFIX):
            continue
        target = dst / entry.name
        res = subprocess.run([CP, "-Rc", str(entry), str(target)], capture_output=True, text=True)
        if res.returncode != 0:
            raise S.SetupError(f"copying the SwiftPM cache repository {entry} to {target} failed "
                               f"(cp exit {res.returncode}): {res.stderr.strip()}")
        copied.append(target)
    return copied


def _check_plain(what: str, s: str) -> None:
    """ValueError when `s` could break out of the gitconfig line it goes into: whitespace or a control character
    (a newline would start a new line, so a new key or section), `"` or `\\` (both end or escape the quoted section
    name, and git unescapes them in a value), or `#` and `;` (git reads either as the start of a comment in an
    unquoted value, so a URL holding one would be cut short and rewrite a shorter URL than its own)."""
    bad = [c for c in s if c.isspace() or ord(c) < 0x20 or ord(c) == 0x7f or c in '"\\#;']
    if bad:
        raise ValueError(f"{what} not usable in the run's gitconfig: {s!r} holds {bad[0]!r}")


def origin_urls(repos_dir) -> list[tuple[Path, str]]:
    """(entry, remote.origin.url) for every entry of `repos_dir`, sorted; the url is "" when the entry has no
    config or no origin url (git's exit status is not checked: either way there is no rewrite for it). The url is as
    git reads it, so a quoted or escaped value in the config is checked after git unescapes it.

    Only the one newline git appends to its output is cut off; the value is not stripped: a quoted value can end in an escaped
    newline or keep spaces at either end, and trimming those would hand gitconfig_text a different url than the
    one in the config, which it would then rewrite. Whatever whitespace is left reaches _check_plain and is refused."""
    out = []
    for entry in _entries(repos_dir):
        # Through rr/gitsafe.py with no repository: `config --file` reads that one file and starts no command; the
        # safe flags keep every git the harness runs on one form.
        url = gitsafe.run(None, "config", "--file", str(entry / "config"), "--get", "remote.origin.url").stdout
        url = url[:-1] if url.endswith("\n") else url
        out.append((entry, url))
    return out


def gitconfig_text(repos_dir) -> str:
    """The run's ~/.gitconfig: for each entry of `repos_dir` with an origin url, in sorted order, one
    `[url "file://<entry>"]` block whose insteadOf lines are the url with and without .git (a Package.swift may
    name either form). The text is the one round 1's harness writes, byte for byte. ValueError when a url or the path
    of an entry with one holds whitespace, a control character, `"`, `\\`, `#` or `;`, and when the url without
    .git is empty (a url of just ".git"): its bare-form line would be an empty `insteadOf =`, which git matches as a
    prefix of every URL, so every fetch would go to that one copy."""
    blocks = []
    for entry, url in origin_urls(repos_dir):
        if not url:
            continue
        _check_plain("url", url)
        _check_plain("path", str(entry))
        base = url[:-4] if url.endswith(".git") else url
        if not base:
            raise ValueError(f"url not usable in the run's gitconfig: {url!r} is empty without .git")
        blocks.append(f'[url "file://{entry}"]\n\tinsteadOf = {base}.git\n\tinsteadOf = {base}\n')
    return "".join(blocks)


def without_rewrite(copied, text: str) -> list[Path]:
    """The copies `text` (a gitconfig_text) holds no rewrite for: SwiftPM can reach them only by a URL nobody
    redirects, which the closed network refuses. A copy has a rewrite exactly when its section header is in the
    text (the header is quoted, and gitconfig_text refuses a path holding a quote, so one path cannot match
    another's header)."""
    return [p for p in copied if f'[url "file://{p}"]' not in text]


def install(root, src) -> tuple[list[Path], str]:
    """Copy `src`'s third-party repositories into <root>/home/swiftpm-cache/repositories (the run's HOME is
    S.RUN_HOME_DIR) and write <root>/home/.gitconfig with gitconfig_text of that folder, through S.safe_write.
    Returns (the copies, the gitconfig text). S.SetupError when the folder resolves outside `root`, a copy fails or
    the gitconfig cannot be written new; FileExistsError from copy_repositories when the repositories folder already
    exists; ValueError from gitconfig_text."""
    root = Path(root)
    home = root / S.RUN_HOME_DIR
    dst = home / CACHE_DIR / REPOS_DIR
    # The unsandboxed setup writes here: refuse a HOME that resolves outside the run root before copying into it.
    S.contained(dst, root)
    copied = copy_repositories(src, dst)
    text = gitconfig_text(dst)
    S.safe_write(home / ".gitconfig", text.encode(), root)
    return copied, text
