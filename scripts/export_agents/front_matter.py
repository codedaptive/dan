"""front_matter: splits a catalog markdown file into its `key: value` front matter and its body."""
import re

FRONT = re.compile(r"---\n(.*?)\n---\n\n?(.*)", re.S)


def front_matter(text: str) -> tuple[dict[str, str], dict[str, int], str, int]:
    """Returns (meta, lines, body, body_line): each key's value and 1-based file line, the body, and the body's first
    line. One line per key, as the catalog's generate.py reads it. A file with no front matter is all body."""
    m = FRONT.match(text)
    if not m:
        return {}, {}, text, 1
    meta, lines = {}, {}
    for n, line in enumerate(m.group(1).splitlines(), 2):
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
        lines[key.strip()] = n
    return meta, lines, m.group(2), text[:m.start(2)].count("\n") + 1
