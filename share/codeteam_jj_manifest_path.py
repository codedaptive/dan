"""codeteam_jj_manifest_path: CODETEAM_MANIFEST's path with ~ expanded, for codeteam_jj.codeteam_manifest_path."""

import os


def codeteam_manifest_path(environ) -> str:
    """Return CODETEAM_MANIFEST from environ with ~ expanded, or "" when it is unset or empty. Every reader of the
    path in share/ outside share/claude-hooks takes it from here, so none of them expands ~ on its own."""
    return os.path.expanduser(environ.get("CODETEAM_MANIFEST") or "")
