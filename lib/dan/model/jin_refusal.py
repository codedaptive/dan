from typing import NotRequired, TypedDict


class JinRefusal(TypedDict):
    message: str
    files: NotRequired[list[str]]
