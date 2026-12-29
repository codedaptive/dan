"""A feature graph refusal: 3 a bad dependency, 4 an absent parent, 5 a store fault."""


class FeatureError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
