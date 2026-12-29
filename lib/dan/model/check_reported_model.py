from .model_family_mismatch import ModelFamilyMismatch
from .route import family_of


def check_reported_model(assigned: str, reported: str,
                         grok_models: list[str] | tuple[str, ...] = ()) -> ModelFamilyMismatch | None:
    family = family_of(assigned, grok_models)
    if family is not None and family == family_of(reported, grok_models):
        return None
    return ModelFamilyMismatch(assigned, reported)
