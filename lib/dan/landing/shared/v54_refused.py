from dan.landing.shared.commands import REFUSED


class V54Refused(SystemExit):
    def __init__(self, line: str) -> None:
        super().__init__(REFUSED)
        self.line = line
