# diff_test_moves: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def _hunk_lines(diff: str) -> tuple[list[str], list[str]]:
    """The added and removed lines of a `git diff -U0` of one file, without their +/- and without the file headers."""
    lines = diff.splitlines()
    body = lines[next((i for i, line in enumerate(lines) if line.startswith("@@")), len(lines)):]
    return [line[1:] for line in body if line[:1] == "+"], [line[1:] for line in body if line[:1] == "-"]


def diff_test_moves(tree, base: str, head: str, code: list[str],
                    globs: Iterable[str]) -> tuple[list[dict], list[str]] | None:
    """test_moves from base to head (commits or trees), read with exact renames only (-M100%): the test moves, and
    `code` (diff_code_files' code for the same delta) without the moves into integration or validation (D576). None
    when git's raw diff fails; a file whose own diff fails has no changed lines, so it is no move."""
    raw = git(tree, "diff", "--raw", "-z", "-M100%", "--no-abbrev", base, head, check=False)
    if raw.returncode:
        return None
    return test_moves(raw.stdout, lambda path: _hunk_lines(
        git(tree, "diff", "-U0", base, head, "--", path, check=False).stdout), code, globs)
