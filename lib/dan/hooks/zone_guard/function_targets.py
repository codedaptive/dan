import re
from os.path import basename

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.shell_lines import SHELL_LINES, SHELL_STDIN
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.matched_groups import matched_groups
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


def _setter_functions(definitions, parts, targets, mentions):
    setters, callers = set(), {}
    for name, first, last in definitions:
        if first is None or any(part in targets or _sets_variable(part) for part in parts[first:last + 1]):
            setters.add(name)
            continue
        for called, indices in mentions.items():
            if not indices.isdisjoint(range(first, last + 1)):
                callers.setdefault(called, set()).add(name)
    pending = setters.copy()
    while pending:
        reached = callers.get(pending.pop(), set()) - setters
        setters.update(reached)
        pending.update(reached)
    return setters


def function_targets(toks: list[str], parts: list[tuple[str, ...]], targets: dict[tuple[str, ...], list[str]]) -> None:
    if "function" not in toks and "(" not in toks:
        return
    definitions = list(_definitions(toks, parts))
    mentions = {name: _mentions(name, parts) for name, _, _ in definitions}
    setters = _setter_functions(definitions, parts, targets, mentions)
    for name, _, last in definitions:
        if name not in setters:
            continue
        for i in mentions[name]:
            if i > last:
                targets.setdefault(parts[i], []).append("$")
