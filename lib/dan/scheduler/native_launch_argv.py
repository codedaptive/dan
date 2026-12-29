"""The local stand-in for runtime's native_launch_argv."""
from __future__ import annotations

from dan.model.harness import Harness, Selection


def native_launch_argv(binary: str, folder: str, selection: Selection,
                       thread_id: str | None = None) -> list[str]:
    argv = [binary, "--model", selection.model]
    match selection.harness:
        case Harness.AGY:
            resume = "--conversation"
        case Harness.GROK:
            argv.extend(["--cwd", folder])
            resume = "--resume"
        case _:
            raise ValueError(f"{selection.harness.value}-unavailable: unsupported-harness")
    if thread_id is not None:
        argv.extend([resume, thread_id])
    return argv
