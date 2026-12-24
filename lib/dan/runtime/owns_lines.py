import re
import tomllib


_TOKEN = re.compile(
    r'(?P<header>^[ \t]*\[\[?[^\]\n]+\]\]?)'
    r'''|(?P<key>^[ \t]*(?:[\w-]+|"[^"\n]*"|'[^'\n]*')[ \t]*=)'''
    r'|(?P<string>"""(?:\\.|[^\\])*?"""(?!")|'
    r"'''[\s\S]*?'''(?!')|"
    r'''"(?:\\.|[^"\\])*"|'[^']*')'''
    r'|(?P<end>\])|#[^\n]*',
    re.MULTILINE | re.DOTALL,
)


def _tables(text: str):
    header = key = ""
    fields = []
    line = 1
    start = 0
    for token in _TOKEN.finditer(text):
        line += text.count("\n", start, token.start())
        start = token.start()
        match token.lastgroup:
            case "header":
                yield header, fields
                header = token.group().strip()
                fields = []
                key = ""
            case "key":
                key = token.group()[:-1].strip().strip("\"'")
            case "end":
                key = ""
            case "string" if key in ("name", "path", "owns", "orchestrator_owns"):
                fields.append((key, tomllib.loads("v=" + token.group())["v"], line))
    yield header, fields


def owns_lines(text: str) -> dict[tuple[str, str], int]:
    lines = {}
    for header, fields in _tables(text):
        if not header:
            lines.update({(key, value): line for key, value, line in fields if key == "orchestrator_owns"})
        elif re.fullmatch(r'''\[\[\s*["']?lanes["']?\s*\]\]''', header):
            owner = next((value for key, value, _ in fields if key == "name"), None)
            if owner:
                lines.update({(owner, value): line for key, value, line in fields if key in ("owns", "path")})
    return lines
