"""exit_dialog: does a screen show Claude's "Background work is running" question after an /exit."""
from .plain import plain


def exit_dialog(screen: str) -> bool:
    """True when the screen, its escapes removed, shows the dialog's title and one of its exit choices
    ("1. Exit and stop tasks", "2. Move to background and exit")."""
    text = "\n".join(plain(line) for line in screen.splitlines())
    return "Background work is running" in text and (
        "Exit and stop tasks" in text or "Move to background and exit" in text)
