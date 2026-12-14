"""transcript_path: the file holding a session's transcript."""
import os

from .project_dirs import project_dirs


def transcript_path(ports, rec, projects_dir, hint=None, subdirs=None):
    """The session's transcript: the file state.json records, then `hint` (the path its status-line record gives),
    each only when it is named <sid>.jsonl and exists; else the newest <projects_dir>/*/<sid>.jsonl, looked for in
    subdirs (the projects folder's subfolders, listed once by the caller) when given. The record is not written."""
    sid = rec.get("sid")
    if not sid:
        return None
    for recorded in (rec.get("transcript"), hint):
        if recorded and os.path.basename(recorded) == f"{sid}.jsonl" and ports.files.exists(recorded):
            return recorded
    folders = project_dirs(ports, projects_dir) if subdirs is None else subdirs
    hits = sorted((p for p in (d / f"{sid}.jsonl" for d in folders) if ports.files.exists(p)), key=lambda p: ports.files.info(p).mtime)
    return str(hits[-1]) if hits else None
