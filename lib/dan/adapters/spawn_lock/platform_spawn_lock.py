"""The lock hand-over primitive for this platform, or None where msvcrt imports."""
from dan.adapters.spawn_lock.pass_fds_lock import PassFdsLock


def platform_spawn_lock() -> PassFdsLock | None:
    try:
        import msvcrt
    except ImportError:
        return PassFdsLock()
    return None
