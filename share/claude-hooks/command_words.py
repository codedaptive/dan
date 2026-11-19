"""The words of one part of a shell command from the program it runs on; harness-guard.py uses it."""


def command_words(words):
    """One part's words from the program it runs on: its VAR=value prefixes dropped."""
    start = next((i for i, w in enumerate(words) if "=" not in w or w.startswith(("/", "~", "."))), len(words))
    return words[start:]
