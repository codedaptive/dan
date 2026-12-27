import re
from os.path import basename

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.matched_groups import matched_groups
from dan.hooks.zone_guard.setter_names import setter_names
from dan.hooks.zone_guard.split_redirects import split_redirects


def _name(grouped, end, header):
    while end and grouped[end - 1] == ";":
        end -= 1
    if len(header) == 2 and header[0] == "function" and grouped[end - 2:end] == list(header):
        return header[1]
    if len(header) == 1 and grouped[end - 3:end] == [header[0], "(", ")"]:
        return header[0]
    return None


def _definitions(toks, parts):
    grouped = [word for token in toks for word in ((";", "{") if token == "{" else (token,))]
    for start, _, first, last in matched_groups(grouped):
        if grouped[start] == "{" and first and (name := _name(grouped, start, parts[first - 1])):
            yield name, first, last


def _sets_variable(part):
    raw, _ = split_redirects(list(part))
    prefix, words = strip_prefix(raw)
    if any(key.isidentifier() for key in prefix) or declared_pairs(words) is not None:
        return True
    return bool(words and setter_names(basename(words[0]), words[1:]))


def function_targets(toks: list[str], parts: list[tuple[str, ...]], targets: dict[tuple[str, ...], list[str]]) -> None:
    if "{" not in toks:
        return
    for name, first, last in _definitions(toks, parts):
        if not any(part in targets or _sets_variable(part) for part in parts[first:last + 1]):
            continue
        mention = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
        for part in parts[last + 1:]:
            if any(mention.search(word) for word in part):
                targets.setdefault(part, []).append("$")
