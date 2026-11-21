"""The `~pulse` motion word for a working session, or None."""


def _pulse(word, motion):
    return "~pulse" if motion and word == "working" else None
