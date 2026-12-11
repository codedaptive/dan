"""Refused: a session could not take a message now."""


class Refused(Exception):
    """The session could not take the message now (blocked, gone); the loop holds it until something
    changes for the session (its herdr status, or a completed turn), then tries again."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code
