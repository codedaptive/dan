from __future__ import annotations


def receipt_files(folder: Path) -> dict[str, bytes]:
    """{path relative to folder: content} for every file on disk under folder's validation/jin/, tracked or not:
    ccjin writes its receipts untracked, so a capture reads the disk, never git (SPEC-tatertot-stage5 §2, "A receipts
    file set"). A folder without validation/jin/ has none."""
    receipts = folder / "validation" / "jin"
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in sorted(receipts.rglob("*")) if path.is_file()}
