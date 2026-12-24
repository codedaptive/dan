from .model_families import MODEL_FAMILIES
from .model_family import model_family


class ModelRefused(ValueError):
    def __init__(self, reason: str, *, model: object, source: str) -> None:
        super().__init__(reason)
        self.model = model
        self.source = source
        name = model_family(model)
        self.harnesses: tuple[str, ...] = MODEL_FAMILIES[name]["harnesses"] if name is not None else ()

    def with_source(self, source: str) -> "ModelRefused":
        return ModelRefused(str(self), model=self.model, source=source)
