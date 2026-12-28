from dan.landing.shared.commands import REFUSED


class LockRefused(SystemExit):
    def __init__(self) -> None:
        super().__init__(REFUSED)
