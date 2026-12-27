from pathlib import Path

from dan.ports.files import Files
from dan.team.entries import entries


def folder_leads(files: Files, folder: Path, written: list, started_at: float | None,
                 reads: dict | None) -> tuple[dict, dict]:
    """Reuse helper metadata and lead answers until a session or helper dependency changes."""
    if reads is None:
        return {}, {}
    key = ("folder_leads", folder)
    transcripts = tuple((agent, *signature) for _, agent, signature in written)
    metas = tuple(_signature(files, path) for path in sorted(entries(files, folder, "agent-*.meta.json")))
    dependencies = transcripts, metas, _signature(files, folder.parent.with_suffix(".jsonl")), started_at
    if key not in reads or reads[key][0] != dependencies:
        reads[key] = dependencies, {}, {}
    _, metadata, answers = reads[key]
    return metadata, answers


def _signature(files: Files, path: Path) -> tuple[str, int, int] | None:
    try:
        info = files.info(path)
    except OSError:
        return None
    return path.name, info.size, info.mtime_ns
