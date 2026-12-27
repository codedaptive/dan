from __future__ import annotations

from dan.model.harness.selection import Selection


def codex_launch_argv(codex: str, folder: str, stem: str, selection: Selection,
                      thread_id: str | None = None) -> list[str]:
    argv = [codex]
    if thread_id is not None:
        argv.extend(["resume", thread_id])
    argv.extend(["-C", folder, "-p", stem, "-m", selection.model,
                 "-s", "danger-full-access", "-a", "never"])
    return argv
