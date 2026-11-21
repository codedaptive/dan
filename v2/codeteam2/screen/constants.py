"""What several screen readers share: the escape patterns, the input box's ❯ and the selected task-list row."""
import re

SGR = re.compile(r"\x1b\[([0-9;:]*)m")
OTHER_ESC = re.compile(r"\x1b\[[0-9;?]*[A-Za-ln-z]|\x1b\][^\x07]*\x07")
PROMPT = "❯"
RULE_CHARS = set("─━—- ")
# A row of the background-tasks list with the selection marker on it: keyboard focus is in that list, not in the
# input box (Claude Code shows "↑/↓ to select"). Text typed now goes nowhere useful (tessera parity, 2026-11-05:
# "❯ ⏺ main" was read as a draft and its mail held 14 hours).
TASK_ROW_SELECTED = re.compile(r"^\s*❯\s*(?:└\s*)?[⏺◯]\s+\S")
