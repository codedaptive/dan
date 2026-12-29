class CodexLaunchRefused(ValueError):
    def __init__(self, seat: str, reason: str, detail: str) -> None:
        super().__init__(f"{seat}: {reason}: {detail}")
        self.seat = seat
        self.reason = reason
        self.detail = detail
