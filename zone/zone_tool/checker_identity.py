"""checker_identity: a digest of a check's shell text and of the programs that text starts directly (the first word of
each simple command), so a changed one re-runs the check. A program another program starts, or an import from outside
the program's repo, is not in the digest."""
import hashlib
import os
import shlex
import shutil
import subprocess
from pathlib import Path

# Shell operators that end one simple command and start the next.
_SEPARATORS = set("&|;()")


def _words(line):
    """The line's shell tokens; a line shlex cannot split (an open quote, a trailing backslash) splits on spaces."""
    lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return line.split()


def _is_assignment(word):
    """A leading VAR=value word, which sets a variable for the command rather than naming it."""
    name, eq, _ = word.partition("=")
    return bool(eq) and name.isidentifier()


def _redirect_length(words, i):
    """How many tokens the redirection starting at words[i] spans (operator and target, plus a descriptor such as the
    2 of 2>file, which shlex splits off as its own token), or 0 when words[i] starts no redirection."""
    if words[i].isascii() and words[i].isdigit() and words[i + 1:i + 2] and words[i + 1].startswith(("<", ">")):
        return 3
    return 2 if words[i].startswith(("<", ">")) else 0


def _line_first_words(words):
    """Each simple command's first word in one line's tokens, after its leading assignments and redirections."""
    firsts, i, found = [], 0, False
    while i < len(words):
        word, step = words[i], 1
        if word and set(word) <= _SEPARATORS:
            found = False
        elif found:
            pass
        elif redirect := _redirect_length(words, i):
            step = redirect
        elif not _is_assignment(word):
            firsts.append(word)
            found = True
        i += step
    return firsts


def _first_words(text):
    """Each simple command's first word, line by line."""
    return [word for line in text.splitlines() for word in _line_first_words(_words(line))]


def _resolve(root, word):
    """The program file a command word runs (symlinks followed), or None for a shell builtin or a missing program."""
    found = str(Path(root) / word) if "/" in word else shutil.which(word)
    if found is None or not os.path.isfile(found):
        return None
    return os.path.realpath(found)


def _file_part(path):
    """A program file's path, the sha256 of its contents, and, when it is in a git repo, that repo's committed HEAD
    tree, which names the committed code it imports from that repo; uncommitted edits are not in the tree."""
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    r = subprocess.run(["git", "-C", os.path.dirname(path), "rev-parse", "HEAD^{tree}"], capture_output=True,
                       text=True)
    tree = r.stdout.strip() if r.returncode == 0 else ""
    return f"file {path} {digest} {tree}"


def checker_identity(root, text: str) -> str:
    """sha256 hex digest of text and of each program it starts directly (the first word of each simple command): a
    file by its path, contents and repo tree (each file once), a word that resolves to no file (a builtin or a missing
    program) by its name. root is the check's cwd, which a word with a slash is relative to; other words are looked up
    on PATH."""
    parts, seen = [f"text {text}"], set()
    for word in _first_words(text):
        path = _resolve(root, word)
        if path is None:
            parts.append(f"name {word}")
        elif path not in seen:
            seen.add(path)
            parts.append(_file_part(path))
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()
