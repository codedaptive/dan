"""Whether a program word the shell rewrites could become git, for SPEC-branch-flow-v5.5 §8's read-only git rule."""
import re

_OPEN = re.compile(r"\$\([^)]*\)?|`[^`]*`?|\$\{[^}]*\}?|\$\w+|\$.|\{[^}]*\}|\[[^\]]*\]|[*?]|^=")
_DASHED = re.compile(r"-([A-Za-z][\w-]*)")


def could_be_git(word: str) -> str | None:
    """None when the literal text of `word`'s last path part rules out git (`1,$p`, `$HOME/bin/tool`); else the verb
    the last part fixes (`$HOME/bin/git-checkout` and `$V-checkout`: "checkout"; `git-$V`: "$V", a verb nobody can
    know), or "" when some expansion (variables, substitutions, globs, braces, zsh's leading `=`) can name git and the
    verb comes after it."""
    spans = list(_OPEN.finditer(word))
    start, at = 0, 0
    for found in [*spans, None]:
        literal = word[at:found.start() if found else len(word)]
        if "/" in literal:
            start = at + literal.rindex("/") + 1
        at = found.end() if found else at
    last = word[start:]
    opens = [span for span in spans if span.start() >= start]
    if last.startswith("git-") or (not opens and last == "git"):
        return last.removeprefix("git").removeprefix("-")
    if not opens:
        return None
    parts, at = [], start
    for found in opens:
        parts += [re.escape(word[at:found.start()]), ".*"]
        at = found.end()
    tail = word[at:]
    pattern = "".join([*parts, re.escape(tail)])
    if (dashed := _DASHED.fullmatch(tail)) and re.fullmatch(pattern, f"git{tail}", re.S):
        return dashed.group(1)
    return "" if any(re.fullmatch(pattern, sample, re.S) for sample in ("git", "git-x")) else None
