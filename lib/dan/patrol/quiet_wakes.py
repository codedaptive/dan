from dan.model.patrol import WAKES


def quiet_wakes(text: str) -> str:
    for phrase in sorted(WAKES, key=len, reverse=True):
        text = text.replace(phrase, phrase.lower())
    return text
