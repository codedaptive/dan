class FakeTerminal:
    def __init__(self, text: str = "", tty: bool = False) -> None:
        self._lines = iter(text.split("\n"))
        self._tty = tty

    def is_terminal(self) -> bool:
        return self._tty

    def read_line(self) -> str:
        return next(self._lines, "").removesuffix("\r")
