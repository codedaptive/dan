"""checker_identity: a digest of a check's shell text and of every file its words name (path, contents and the
committed tree of the file's repo), except output-redirect targets, so a changed checker re-runs the check. Every word
is a candidate, not only a command's first word: a file named by mistake costs a rerun, a file missed would reuse a
stale clean result. Not covered: a program reached only through a variable at run time or a path relative to a `cd`,
imports from outside a file's repo, uncommitted edits to imported modules, a program a named file starts, a
module run with -m, a toolchain behind a proxy (rustup's cargo) beyond the cross check's `rustc -vV`, a quoted
path with a space in a text shlex cannot split, a glob or `~` word (joined to root literally, never expanded), and a
heredoc body holding a quote (its quote characters are read as quotes)."""
import hashlib
import os
import re
import shlex
from pathlib import Path

from dan.model.errors import GitError
from dan.zone.storage import is_file

# Every character shlex's punctuation_chars gathers into an operator token.
_OPERATOR_CHARS = frozenset("();<>|&")
# The fallback split: whitespace, the operator characters and a backtick separate words.
_FALLBACK_SPLIT = re.compile(r"[\s();<>|&`]+")
# One piece of shell text: an escape, a quoted span (to the text's end if unclosed), a run free of quotes, escapes and
# #, or one other character.
_PIECE = re.compile(r"""\\.|'[^']*'?|"(?:\\.|[^"\\])*"?|[^\\'"#]+|.""", re.S)
# A # after one of these starts a word, so it starts a comment.
_WORD_BREAK = frozenset(" \t\n") | _OPERATOR_CHARS
# One escape pair inside a double-quoted span, so an escaped backslash is never read as the start of a continuation.
_QUOTED_ESCAPE = re.compile(r"\\.", re.S)


def _join_continuation(piece):
    """piece with each line continuation (an unquoted or double-quoted backslash-newline) removed, as the shell does;
    a single-quoted span is literal."""
    if piece == "\\\n":
        return ""
    if piece.startswith('"'):
        return _QUOTED_ESCAPE.sub(lambda m: "" if m.group() == "\\\n" else m.group(), piece)
    return piece


def _strip_comments(text):
    """text with its comments dropped and its line continuations joined. A comment is a # that starts a word outside
    any quote, through to the end of its line; its newline stays and a backslash in it is literal. Quotes are tracked
    across lines; a backslash escapes the next character except inside single quotes."""
    kept, pos = [], 0
    while pos < len(text):
        piece = _PIECE.match(text, pos).group()
        if piece == "#" and (not kept or (kept[-1][0] not in "\\'\"" and kept[-1][-1] in _WORD_BREAK)):
            end = text.find("\n", pos)
            pos = len(text) if end < 0 else end
            continue
        kept.append(piece)
        pos += len(piece)
    # Joined only now, so a # right after a continuation is glued to the word before it, as in the shell.
    return "".join(_join_continuation(piece) for piece in kept)


def shell_tokens(text):
    """The text's shell tokens, split once over the whole text after comments are dropped and line continuations
    joined, so a quote may span lines. A text shlex cannot split (an open quote) splits on whitespace, the operator
    characters and a backtick, with the quote characters stripped; it yields no operators, so a redirect target there
    is kept, which costs only a rerun."""
    stripped = _strip_comments(text)
    lexer = shlex.shlex(stripped, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return list(lexer)
    except ValueError:
        pieces = (p.replace("'", "").replace('"', "") for p in _FALLBACK_SPLIT.split(stripped))
        return [piece for piece in pieces if piece]


def _is_operator(token):
    return set(token) <= _OPERATOR_CHARS


def _words(text):
    """The text's words that may name a file: every token but operators and the target of an output redirect (the
    word after an operator containing > that does not end in `(`, so a >(...) substitution's command stays). A word
    with = also yields its value, the part after the first =."""
    words, after_redirect = [], False
    for token in shell_tokens(text):
        if _is_operator(token):
            after_redirect = ">" in token and not token.endswith("(")
            continue
        if not after_redirect:
            words.append(token)
            if "=" in token:
                words.append(token.partition("=")[2])
        after_redirect = False
    return words


def _resolve(root, word, *, ports):
    """The regular files a word names (symlinks followed): root/word (an absolute word as itself) and, for a word with
    no slash, also the PATH lookup, since the shell runs the PATH program while the word may also name a root file."""
    candidates = [str(Path(root) / word)] + ([ports.which(word)] if "/" not in word else [])
    # os.path.isfile, not Path.is_file: it answers False for a word too long to be a file name instead of raising.
    return [str(ports.files.resolve(found)) for found in candidates if found is not None and is_file(found, ports=ports)]


def _repo_tree(directory, trees, *, ports):
    """The committed HEAD tree of directory's git repo, or "" outside one; asked once per directory (trees)."""
    if directory not in trees:
        try:
            trees[directory] = ports.git.resolve(directory, "HEAD^{tree}")
        except GitError:
            trees[directory] = ""
    return trees[directory]


def _file_part(path, trees, *, ports):
    """A file's path, the sha256 of its contents, and its repo's committed HEAD tree, which names the committed code
    it imports from that repo; uncommitted edits are not in the tree. A file that cannot be read gives a fixed marker,
    so the identity still exists and changes when the file becomes readable."""
    try:
        digest = hashlib.sha256(ports.files.read_bytes(Path(path))).hexdigest()
    except OSError:
        return f"file {path} unreadable"
    return f"file {path} {digest} {_repo_tree(os.path.dirname(path), trees, ports=ports)}"


def checker_identity(root, text: str, *, ports) -> str:
    """sha256 hex digest of text and of every file its words name, except output-redirect targets: each file once, in
    first-seen order, by path, contents and committed repo tree. root is the check's cwd, which a relative word is
    taken against; a word with no slash names both the root file and the PATH program, each that exists. A word that
    names no file adds nothing: the text covers it."""
    parts, seen, trees = [f"text {text}"], set(), {}
    for word in _words(text):
        for path in _resolve(root, word, ports=ports):
            if path not in seen:
                seen.add(path)
                parts.append(_file_part(path, trees, ports=ports))
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()
