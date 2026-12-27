import re
from os.path import basename

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.literal_words import literal_words
from dan.hooks.words.shell_lines import SHELL_LINES, SHELL_STDIN
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.matched_groups import matched_groups
from dan.hooks.zone_guard.segment_targets import segment_targets
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.setter_names import setter_names
from dan.hooks.zone_guard.split_redirects import split_redirects


def _headers(grouped, parts):
    index, inside = -1, False
    for i, word in enumerate(grouped):
        if not segments([word]):
            inside = False
            continue
        if not inside:
            index += 1
            inside = True
        if grouped[i + 1:i + 3] == ["(", ")"]:
            yield word, index, i + 3
        elif i and grouped[i - 1] == "function" and parts[index][:2] == ("function", word):
            yield word, index, i + 1


def _definitions(toks, parts):
    grouped = [word for token in toks for word in ((";", "{") if token == "{" else (token,))]
    braces = {start: (first, last) for start, _, first, last in matched_groups(grouped) if grouped[start] == "{"}
    for name, header, start in _headers(grouped, parts):
        while start < len(grouped) and grouped[start] == ";":
            start += 1
        first, last = braces.get(start, (None, header))
        yield name, first, last


def _sets_variable(part):
    raw, _ = split_redirects(list(part))
    prefix, words = strip_prefix(raw)
    if any(key.isidentifier() for key in prefix) or declared_pairs(words) is not None:
        return True
    if not words:
        return prefix.get(" split") not in (None, "", SHELL_STDIN) and any(basename(w) in SHELL_LINES for w in raw)
    command = basename(words[0])
    return (command in ("eval", "source", ".") or "$" in words[0] or "`" in words[0]
            or bool(setter_names(command, words[1:])))


def _mentions(name, parts):
    mention = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
    return {i for i, part in enumerate(parts) if any(mention.search(word) for word in part)}


def _bodies(toks, parts, targets):
    for name, first, last in _definitions(toks, parts):
        body = parts[first:last + 1] if first is not None else None
        if body and any(part in targets or _sets_variable(part) for part in body):
            body = None
        yield name, last, body


def _eval_bodies(parts):
    for index, part in enumerate(parts):
        if "eval" not in part:
            continue
        raw, _ = split_redirects(list(part))
        _, words = strip_prefix(raw)
        if words[:1] != ["eval"]:
            continue
        text = " ".join(words[1:]).removeprefix("-- ")
        try:
            inner = tokens(text)
        except ValueError:
            for name in re.findall(r"(?:\bfunction\s+([\w-]+)|([\w-]+)\s*\(\s*\))", text):
                yield name[0] or name[1], index, None
            continue
        found = segment_targets(inner, literal_words(text, inner))
        for name, _, body in (*_bodies(inner, *found), *_eval_bodies(found[0])):
            yield name, index, body


def _setter_functions(definitions, names):
    setters, callers = set(), {}
    for name, _, body in definitions:
        if body is None:
            setters.add(name)
            continue
        for called in names:
            if _mentions(called, body):
                callers.setdefault(called, set()).add(name)
    pending = setters.copy()
    while pending:
        reached = callers.get(pending.pop(), set()) - setters
        setters.update(reached)
        pending.update(reached)
    return setters


def function_targets(toks: list[str], parts: list[tuple[str, ...]], targets: dict[tuple[str, ...], list[str]]) -> None:
    if "function" not in toks and "(" not in toks and "eval" not in toks:
        return
    definitions = [*_bodies(toks, parts, targets), *_eval_bodies(parts)]
    mentions = {name: _mentions(name, parts) for name, _, _ in definitions}
    setters = _setter_functions(definitions, mentions)
    for name, last, _ in definitions:
        if name not in setters:
            continue
        for i in mentions[name]:
            if i > last:
                targets.setdefault(parts[i], []).append("$")
