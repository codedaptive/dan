from __future__ import annotations


def replay_receipts(folder: Path, file_set: dict[str, bytes | None]) -> None:
    """Replay a receipts file set (receipts_file_set) in folder: write each new or changed file, its folders made,
    and delete each removed file only if it is still there. A receipt's name is its content's hash, so replaying a
    set twice, or onto a folder that already holds part of it, changes nothing more (SPEC-tatertot-stage5 §2)."""
    for path, content in file_set.items():
        target = folder / path
        if content is None:
            target.unlink(missing_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
