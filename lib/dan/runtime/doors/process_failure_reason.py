from dan.model.errors import ProcessError


def process_failure_reason(exc: ProcessError) -> str:
    return "timed out" if exc.timeout is not None else "did not start"
