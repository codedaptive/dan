"""The ~/.claude/projects folder name Claude Code gives a working directory: every character that is not an ASCII
letter or digit becomes "-"."""

import re


def project_folder(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", path)
