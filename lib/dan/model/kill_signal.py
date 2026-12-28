from dan.model.platform_signals import platform_signals


def kill_signal() -> int:
    return platform_signals("SIGKILL", "SIGTERM")[0]
