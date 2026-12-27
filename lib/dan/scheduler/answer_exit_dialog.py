from typing import Literal

from dan.ports.scheduler import Screen
from dan.ports.terminals import Terminals


def answer_exit_dialog(terminals: Terminals, screen: Screen, address: str,
                       choice: str) -> Literal["enter", "esc"] | None:
    terminals.keys(address, [choice[0]])
    text = terminals.read(address, lines=20)
    if not screen.exit_dialog(text):
        return None
    selected = any(line.lstrip().startswith("❯") and choice in line for line in text.splitlines())
    key: Literal["enter", "esc"] = "enter" if selected else "esc"
    terminals.keys(address, [key])
    return key
