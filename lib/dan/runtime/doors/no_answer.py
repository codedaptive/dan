from dan.model.moot_failure import MootFailure


def is_no_answer(failure: MootFailure) -> bool:
    return failure.kind in ("timeout", "missing-data") or "not available" in failure.text
