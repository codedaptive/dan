from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords


def _brace_body(toks, start):
    if start is None or "}" not in toks:
        return None
    end = len(toks) - 1 - toks[::-1].index("}")
    for index in range(1, end):
        if toks[index] != "{" or not toks[index - 1].endswith((";", ")")):
            continue
        if len(segments(toks[:index])) > start and segments(toks[index + 1:end]):
            return start
    return None


def loop_condition(toks: list[str]) -> int | None:
    if "while" not in toks and "until" not in toks:
        return None
    start = None
    body = False
    for index, part in enumerate(segments(toks)):
        words = strip_keywords(part)
        keywords = part[:len(part) - len(words)]
        if start is None:
            if {"while", "until"}.intersection(keywords):
                start = index
            continue
        body = body or "do" in keywords
        if body and words:
            return start if words[0] != "done" else None
    return _brace_body(toks, start)
