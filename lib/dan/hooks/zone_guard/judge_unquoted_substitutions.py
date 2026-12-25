import os
import re

from dan.hooks.words.deny import deny
from dan.hooks.words.strip_prefix import strip_prefix

from dan.hooks.zone_guard.inner_git import inner_git
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.strip_keywords import strip_keywords
from dan.hooks.zone_guard.unknown_folder import unknown_folder
from dan.hooks.zone_guard.unread_tilde import unread_tilde


def _closing(toks, i):
    """The index of the token closing the `(` token at toks[i], its parens counted; None when none closes it."""
    depth = 0
    for k in range(i, len(toks)):
        if re.fullmatch(r"[()]+", toks[k]):
            depth += toks[k].count("(") - toks[k].count(")")
            if depth <= 0:
                return k
    return None


def _commands(toks):
    """{index in segments(toks) of the segment a command starts in: its words} for each command of `toks` holding an
    unquoted `$( )` span: its words up to the separator after its last span (a token segments() splits at), each span
    one word (`$(which git)`). Inner tokens are skipped: check_command judges a span's inner command as a line."""
    found, words, spans, start, i = {}, [], False, 0, 0
    while i < len(toks):
        t = toks[i]
        end = _closing(toks, i + 1) if t.endswith("$") and toks[i + 1:i + 2] == ["("] and segments([t]) else None
        if end is not None:
            words.append(f"{t}({' '.join(toks[i + 2:end])})")
            spans, i = True, end + 1
            continue
        if segments([t]):
            words.append(t)
        else:
            if spans:
                found[len(segments(toks[:start]))] = words
            words, spans, start = [], False, i + 1
        i += 1
    if spans:
        found[len(segments(toks[:start]))] = words
    return found


def _folder(ctx, word, cwd):
    if "$" in word:
        return None
    if unread_tilde(ctx, word):
        unknown_folder(ctx, word)
        deny(f"the folder `{word}`: a quoted ~ or a ~+, ~- or ~N folder ahead of a $( ) command, which the shell does "
             "not run in the folder the guard would judge; name the folder without quotes around the ~")
    return resolve(ctx, word, cwd or ctx.SWT)


def judge_unquoted_substitutions(ctx, toks: list[str], starts: list[str | None], stdins: list[list[object]]) -> None:
    """Judges through inner_git each command of the line `toks` whose words hold an unquoted `$( )` span (`parallel
    $(which git) branch -D zone/x ::: a`), with the words after the span's `)` that segments() puts in a segment of
    their own: run from the folder its segment starts in (`starts`, by segment index), its keywords, redirects, VAR=
    and wrappers read as check_command reads them (env -C and sudo -D's folder; a command env -S or sudo -s runs is a
    line check_command judges on its own)."""
    for n, words in _commands(toks).items():
        words = split_redirects(strip_keywords(words))[0]
        own, words = strip_prefix(words)
        if not words or " split" in own:
            continue
        cwd = starts[n]
        if " cwd" in own:
            cwd = _folder(ctx, own[" cwd"], cwd)
        envs = {k: v for k, v in own.items() if not k.startswith(" ")}
        for sin in stdins[n] or [None]:
            inner_git(ctx, os.path.basename(words[0]), words, cwd, envs, stdin=sin)
