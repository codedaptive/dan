"""The Codex command of a seat's launch script."""
from pathlib import Path


def codex_argv(binary: str, folder: Path, snapshot: str, model: str, thread_id: str | None = None) -> list[str]:
    resume = ["resume", thread_id] if thread_id else []
    return [binary, *resume, "--no-daemon", "-C", str(folder), "-p", Path(snapshot).stem, "-m", model,
            "-s", "danger-full-access", "-a", "never"]
