"""Reading a Claude Code session's screen (herdr `agent read --format ansi`): is someone typing in
its input box, and did its last turn end on an API error.

The input box is the line that starts with ❯ between two horizontal rules. Claude Code shows a
suggested next prompt there in faint text (SGR 2) when the box is empty, so only text drawn at
normal intensity counts as a draft: something a person typed and has not sent. Seen on the smoke
team, 2026-10-25: `❯\\xa0\\x1b[2mSmoke task 4\\x1b[0m` is a suggestion, not a draft.
"""
import re

SGR = re.compile(r"\x1b\[([0-9;:]*)m")
OTHER_ESC = re.compile(r"\x1b\[[0-9;?]*[A-Za-ln-z]|\x1b\][^\x07]*\x07")
PROMPT = "❯"
RULE_CHARS = set("─━—- ")

# Claude Code's own error lines (`⎿  API Error: 529 Overloaded`, usage-limit and credit notices), not
# a bare number that could appear in any conversation.
API_ERROR = re.compile(r"API Error|Request was rejected|usage limit reached|hit your (usage )?limit|"
                       r"credit balance is too low|credentials cooling down", re.I)


def plain(line):
    return OTHER_ESC.sub("", SGR.sub("", line))


def _is_rule(text):
    t = text.strip()
    return len(t) >= 10 and t[:3] == "───"


def typed_text(line):
    """The characters of one ANSI line drawn at normal intensity (faint text dropped)."""
    out, faint, pos = [], False, 0
    line = OTHER_ESC.sub("", line)
    for m in SGR.finditer(line):
        if not faint:
            out.append(line[pos:m.start()])
        for p in (m.group(1) or "0").replace(":", ";").split(";"):
            if p in ("", "0", "22"):
                faint = False
            elif p == "2":
                faint = True
        pos = m.end()
    if not faint:
        out.append(line[pos:])
    return "".join(out)


def draft(ansi_screen):
    """Unsent text a person typed into the session's input box, or "" when the box is empty (or
    shows only Claude Code's faint suggestion), or None when no input box is on screen."""
    lines = ansi_screen.splitlines()
    plains = [plain(x) for x in lines]
    start = None
    for i in range(len(plains) - 1, -1, -1):
        if plains[i].lstrip().startswith(PROMPT):
            start = i
            break
    if start is None:
        return None
    parts = []
    for j in range(start, len(lines)):
        if j > start and _is_rule(plains[j]):
            break
        text = typed_text(lines[j])
        if j == start:
            text = text.lstrip()
            text = text[len(PROMPT):] if text.startswith(PROMPT) else text
        parts.append(text.replace("\xa0", " "))
    return " ".join(p.strip() for p in parts if p.strip())


def api_error(text, last=15):
    """The last API error line in the bottom of a screen, or None."""
    for line in reversed([plain(x) for x in text.splitlines()][-last:]):
        if API_ERROR.search(line):
            return line.strip()[:200]
    return None
