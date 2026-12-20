import re

from dan.hooks.words.shell_keywords import KEYWORDS
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.matched_groups import matched_groups
from dan.hooks.zone_guard.piped_segments import _COMPOUND, piped_segments
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.strip_keywords import strip_keywords

_END = {"if": "fi", "case": "esac"}
_STRUCTURAL = KEYWORDS | _COMPOUND | {"done", "fi", "esac", "in", "repeat"}
_CLOSERS = {"done", "fi", "esac"}
_COMMANDS = {"true", "false", ":", "echo", "printf", "read", "test", "patch", "cat"} | _CLOSERS | _COMPOUND
_LITERAL = re.compile(r"[\w./:=+,@%-]*")


def _command(seg):
    words = strip_keywords([w.replace("`", "") for w in seg])
    return words[0] if words else ":"


def _moves_stdin(segs, ticks):
    if any(seg and seg[0] in _CLOSERS and len(seg) > 1 for seg in segs):
        return True
    words = [w for seg in segs for w in seg]
    if sum(w.count("`") for w in words) > ticks or "coproc" in words:
        return True
    plain = [w.replace("`", "") for w in words]
    if any(not _LITERAL.fullmatch(w) or shell_rewrites(w) for w in plain):
        return True
    for seg in segs:
        words = strip_keywords([w.replace("`", "") for w in seg])
        if _command(seg) not in _COMMANDS or (words[:1] == ["read"] and any(w[:1] in ("-", "+") for w in words)):
            return True
    return False


def _quoted_words(toks, neutral):
    if len(toks) != len(neutral):
        return None
    words = set()
    for i, (t, plain) in enumerate(zip(toks, neutral)):
        if t == plain:
            continue
        if t in {"(", ")", "{", "}"}:
            words.add(i)
        elif not segments([t]) or t in _STRUCTURAL or "`" in t or t.endswith(("$", "<(", ">(")):
            return None
    return frozenset(words)


def _compounds(segs):
    stack = []
    for i, seg in enumerate(segs):
        lead = seg[:len(seg) - len(strip_keywords(seg)) + 1]
        for j, word in enumerate(lead):
            if word in _COMPOUND:
                stack.append((_END.get(word, "done"), i))
            elif stack and word == stack[-1][0]:
                _, first = stack.pop()
                if j == len(seg) - 1:
                    yield first, i


def _backticks(segs):
    opened = None
    for i, seg in enumerate(segs):
        for word in seg:
            for _ in range(word.count("`")):
                if opened is None:
                    opened = i
                else:
                    yield opened + 1, i
                    opened = None


def _substitution(toks, start):
    if toks[start].endswith(("<(", ">(")):
        return True
    return start > 0 and toks[start].startswith("(") and toks[start - 1].endswith("$")


def _spans(toks, words, segs, direct):
    for first, last in _compounds(segs):
        if direct[first]:
            yield first, last, False, 0
    for start, _, first, last in matched_groups(toks, words):
        if first > last:
            continue
        if _substitution(toks, start):
            yield first, last, True, 0
        elif direct[first]:
            yield first, last, False, 0
    for first, last in _backticks(segs):
        yield first, last, True, 2


def enclosed_segments(cmd: str) -> list[bool]:
    toks = tokens(cmd)
    segs = segments(toks)
    enclosed = [False] * len(segs)
    try:
        words = _quoted_words(toks, tokens(cmd, neutral=True))
    except ValueError:
        return enclosed
    if words is None or any(not segments([t]) and "&" in t.replace("&&", "") for t in toks):
        return enclosed
    direct = [fed for _, fed in piped_segments(toks)]
    for first, last, substitution, ticks in sorted(_spans(toks, words, segs, direct)):
        if substitution and not (direct[first - 1] or enclosed[first - 1]):
            continue
        if _moves_stdin(segs[first - (ticks > 0):last + 1], ticks):
            continue
        enclosed[first:last + 1] = [True] * (last - first + 1)
    return enclosed
