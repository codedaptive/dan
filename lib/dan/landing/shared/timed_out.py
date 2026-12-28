def timed_out(error: BaseException) -> str | None:
    seconds = getattr(error, "timeout", None)
    return None if seconds is None else f"timed out after {seconds:g}s"
