"""The error a herdr command raises: herdr's own error code and message."""


class HerdrError(Exception):
    def __init__(self, code, message=""):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
