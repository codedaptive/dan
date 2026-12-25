"""What several screen readers share: the escape patterns, the input box's ❯ and the selected task-list row."""
import re

SGR = re.compile(r"\x1b\[([0-9;:]*)m")
OTHER_ESC = re.compile(r"\x1b\[[0-9;?]*[A-Za-ln-z]|\x1b\][^\x07]*\x07")
PROMPT = "❯"
TASK_ROW_SELECTED = re.compile(r"^\s*❯\s*(?:└\s*)?[⏺◯]\s+\S")
