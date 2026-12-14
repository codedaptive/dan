import re

from dan.hooks.words.shell_value import shell_value


def session_value(ctx, word: str, line: str) -> str | None:
    if "$" not in word:
        return shell_value(word, {})
    bare = set(re.findall(r"(?<![${])\b[A-Za-z_][A-Za-z_0-9]*\b", line))
    value = shell_value(word, {k: v for k, v in ctx.env.items() if k not in bare})
    return None if value and re.search(r"\s", value) else value
