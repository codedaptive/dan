from dataclasses import dataclass


@dataclass(frozen=True)
class ScratchMoot:
    url: str
    estate_id: str
