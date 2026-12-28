import signal


def platform_signals(*names: str) -> list[int]:
    return [number for name in names if (number := getattr(signal, name, None)) is not None]
