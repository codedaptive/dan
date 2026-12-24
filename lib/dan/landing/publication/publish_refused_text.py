from dan.model.errors import PublishRefused


def publish_refused_text(refused: PublishRefused, position: str, base: str, again: str) -> str:
    return (
        f"publish refused: {refused}; integration reset to {position}; once the orchestrator accepts "
        f"the moved {base} (accept-positions), {again}"
    )
