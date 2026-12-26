from dan.hooks.words.shell_keywords import KEYWORDS
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.separator_words import separator_words
from dan.hooks.zone_guard.stdin_file import stdin_file


def _closers(toks):
    leading = True
    for i, t in enumerate(toks):
        if not segments([t]):
            leading = True
            if t in ("}", ")"):
                yield i
        elif leading and t in ("done", "fi", "esac"):
            yield i
        elif t not in KEYWORDS:
            leading = False


def closer_stdins(ctx, toks, cwd):
    found = []
    for i in _closers(toks):
        sin = stdin_file(ctx, separator_words(toks, i + 1), cwd)
        if sin is not None and sin not in found:
            found.append(sin)
    return found
