from collections.abc import Iterable

from dan.landing.comment_only.lexers import code_text
from dan.landing.shared.commands import git
from dan.paths.moves import test_moves
from dan.ports.landing import LandingPorts


def _blob(ports: LandingPorts, tree, sha: str) -> str | None:
    r = ports.proc.run(["git", "-C", str(tree), "cat-file", "blob", sha], stdin=None)
    if r.returncode:
        return None
    try:
        return r.stdout.decode()
    except UnicodeDecodeError:
        return None


def _comment_change(ports: LandingPorts, tree, meta: str, path: str) -> bool:
    """A raw diff row of a modified file, mode unchanged, in a language with a rule whose text without comments is
    the same on both sides."""
    old_mode, new_mode, old_sha, new_sha, status = meta[1:].split()
    if status != "M" or old_mode != new_mode:
        return False
    old, new = _blob(ports, tree, old_sha), _blob(ports, tree, new_sha)
    if old is None or new is None:
        return False
    text = code_text(path, old)
    return text is not None and text == code_text(path, new)


def diff_code_files(
    ports: LandingPorts, tree, base: str, head: str, doc_suffixes: Iterable[str]
) -> tuple[list[str], list[str]] | None:
    """The files changed from base to head (commits or trees; merges included) and, among them, the code: every file
    that is neither a document nor a comment-only change (_comment_change). An added, deleted or renamed code file, or
    one the rule cannot read, is code (D412). None when git's raw diff fails."""
    raw = git(ports, tree, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", base, head, check=False)
    if raw.returncode:
        return None
    fields = (getattr(raw, "stdout", "") or "").split("\0")
    rows = [(meta, path) for meta, path in zip(fields[0::2], fields[1::2]) if meta.startswith(":")]
    docs = tuple(doc_suffixes)
    return (
        [path for _, path in rows],
        [path for meta, path in rows if not path.endswith(docs) and not _comment_change(ports, tree, meta, path)],
    )


def _hunk_lines(diff: str) -> tuple[list[str], list[str]]:
    """The added and removed lines of a `git diff -U0` of one file, without their +/- and without the file headers."""
    lines = diff.splitlines()
    body = lines[next((i for i, line in enumerate(lines) if line.startswith("@@")), len(lines)) :]
    return [line[1:] for line in body if line[:1] == "+"], [line[1:] for line in body if line[:1] == "-"]


def diff_test_moves(
    ports: LandingPorts, tree, base: str, head: str, code: list[str], globs: Iterable[str]
) -> tuple[list[dict], list[str]] | None:
    """test_moves from base to head (commits or trees), read with exact renames only (-M100%): the test moves, and
    `code` (diff_code_files' code for the same delta) without the moves into integration or validation (D576). None
    when git's raw diff fails; a file whose own diff fails has no changed lines, so it is no move."""
    raw = git(ports, tree, "diff", "--raw", "-z", "-M100%", "--no-abbrev", base, head, check=False)
    if raw.returncode:
        return None
    return test_moves(
        raw.stdout,
        lambda path: _hunk_lines(git(ports, tree, "diff", "-U0", base, head, "--", path, check=False).stdout),
        code,
        globs,
    )
