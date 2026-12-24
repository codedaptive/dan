from __future__ import annotations

from dan.manifest.integration_folder_path import integration_folder_path
from dan.ports.files import Files


def integration_holder_ok(files: Files, repo, m, stem: str, integ: str, records: list[dict]) -> bool:
    allowed = {files.realpath(repo), files.realpath(files.expanduser(integration_folder_path(m, stem)))}
    return all(files.realpath(r["worktree"]) in allowed for r in records if r.get("branch") == f"refs/heads/{integ}")
