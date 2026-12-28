from collections.abc import Container

_GUARDED = frozenset({
    "PARALLEL", "PARALLEL_HOME", "PARALLEL_SHELL",
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR",
})


def session_guarded(session: Container[str]) -> frozenset[str]:
    return frozenset(name for name in _GUARDED if name in session)
