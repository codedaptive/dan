"""path_stamp: what a path holds now, as a short string two reads of the same content give alike."""
import hashlib
import os
import stat
from pathlib import Path


def path_stamp(ctx, p: Path) -> str:
    """Judged by os.lstat's mode: "missing" for no entry, "dir" for a folder (a nested repository included: its content
    is not read), "link:" and the hash of its target text for a symbolic link (never followed), "file:" and the
    SHA-256 of the content for a regular file, else "special:" and the octal mode (a FIFO, socket or device is never
    opened: opening a FIFO waits for a writer, and would hang the hook). A hash, not size and mtime: a write within
    the same second with the same size still shows."""
    try:
        mode = ctx.ports.files.link_mode(p)
    except FileNotFoundError:
        return "missing"
    if stat.S_ISDIR(mode):
        return "dir"
    if stat.S_ISLNK(mode):
        return "link:" + hashlib.sha256(os.fsencode(ctx.ports.files.link_target(p))).hexdigest()
    if not stat.S_ISREG(mode):
        return f"special:{mode:o}"
    digest = hashlib.sha256()
    offset = 0
    while block := ctx.ports.files.read_bytes(p, offset=offset, limit=262144):
        digest.update(block)
        offset += len(block)
    return "file:" + digest.hexdigest()
