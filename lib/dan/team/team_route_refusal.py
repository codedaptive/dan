from dan.model.errors import ProcessError


class RouteRefusal(ProcessError):
    def __init__(self, message: str, refusal: str):
        super().__init__(message)
        self.refusal = refusal
