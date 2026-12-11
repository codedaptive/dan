class Denied(Exception):
    """A refusal: str(e) is its text; e.ask is None or the refused (path, kind) that ask_orc may name."""

    def __init__(self, what, ask=None):
        super().__init__(what)
        self.ask = ask
