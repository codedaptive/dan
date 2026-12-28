class RefusedExit(SystemExit):
    def __init__(self, code: int, message: str = "") -> None:
        super().__init__(code)
        self.message = message
