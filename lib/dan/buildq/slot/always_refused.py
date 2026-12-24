class AlwaysRefused(Exception):
    """codeteam-slot --always would not run its command: code 2 for a refused or bad call, 7 for a queue fault, 4
    for a deadline that passed before the ticket came. The message is one line, the program's name and the reason."""

    def __init__(self, code: int, reason: str) -> None:
        self.code = code
        self.reason = reason
        super().__init__(reason)

    def __str__(self) -> str:
        return " ".join(f"ccdan slot: {self.reason}".splitlines())
