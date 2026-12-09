"""The team's jj config file, if there is one, found from the caller's environment, for callers outside this library
that run jj (SPEC v5.5 §11: no tool needs it)."""

from collections.abc import Mapping
import os
from pathlib import Path

import codeteam_jj


def team_jj_config(environ: Mapping[str, str]) -> Path | None:
    """Return the team's jj config: JJ_CONFIG when non-empty, else the one under the CODETEAM_MANIFEST team's land
    folder. Both values are read with ~ expanded (CODETEAM_MANIFEST by codeteam_manifest_path), and the path returned
    is the expanded one.

    Return None when the chosen route names no file: a JJ_CONFIG that is not a file (the manifest is not tried, since
    the caller named JJ_CONFIG), neither variable set, or no file at the team's land/jj-config.toml. There is no
    fallback to ~/.config/jj. A manifest that cannot be read or parsed raises JjError."""
    explicit = environ.get("JJ_CONFIG")
    if explicit:
        named = Path(explicit).expanduser()
        return named if named.is_file() else None
    if "CODETEAM_MANIFEST" not in environ:
        return None
    manifest = Path(codeteam_jj.codeteam_manifest_path(environ)).resolve()
    m = codeteam_jj.codeteam_jj_manifest(manifest)
    # The team folder as bin/codeteam-land's Team.root computes it; its land/ folder holds the jj config.
    root = Path(os.path.expanduser(m.get("worktree_root") or f"~/devlop/team-{manifest.stem}")).resolve()
    config = root / "land" / "jj-config.toml"
    return config if config.is_file() else None
