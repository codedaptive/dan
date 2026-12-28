"""quiet_wakes: text that quotes a waking finding without waking anyone."""
from dan.model.patrol import WAKES


def quiet_wakes(text: str) -> str:
    """Lowercase every WAKES phrase in text, longest first."""
    for phrase in sorted(WAKES, key=len, reverse=True):
        text = text.replace(phrase, phrase.lower())
    return text
