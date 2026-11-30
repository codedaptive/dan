from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def transcript_here(cwd, sid) -> bool:
    """Whether sid's transcript is in the launch folder's own project: Claude Code keys transcripts by launch folder
    (transcript_of's rule), keyed by the real path as the registry keys it."""
    return host.transcript_of(host.os.path.realpath(cwd), sid).exists()
