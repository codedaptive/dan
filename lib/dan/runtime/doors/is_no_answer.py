from dan.model.moot_failure import MootFailure


def is_no_answer(failure: MootFailure) -> bool:
    return (
        failure.kind in ("timeout", "missing-data")
        or (failure.kind == "error" and not failure.reply_keys)
        or "not available" in failure.text
    )
