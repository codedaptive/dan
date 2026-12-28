from dan.model.platform_signals import platform_signals


def interrupts_group(windows: bool, leaders, pid: int, sig: int) -> bool:
    return windows and pid in leaders and sig in platform_signals("SIGINT", "SIGBREAK")
