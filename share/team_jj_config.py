"""The team's jj config file, found from the caller's environment for the jj wrapper (SPEC v5.5 §11)."""

from collections.abc import Mapping
import os
from pathlib import Path
import tomllib

import codeteam_jj


def team_jj_config(environ: Mapping[str, str]) -> Path:
    """Return the team's jj config: JJ_CONFIG when non-empty, else the one under the
    CODETEAM_MANIFEST team's land folder.

    A JJ_CONFIG that is not a file is refused rather than passed over for the manifest, since the caller named it.
    There is no fallback to ~/.config/jj: with neither route, it raises."""
    explicit = environ.get("JJ_CONFIG")
    if explicit:
        if not Path(explicit).is_file():
            raise codeteam_jj.JjError(f"JJ_CONFIG={explicit} is not a file")
        return Path(explicit)
    if "CODETEAM_MANIFEST" not in environ:
        raise codeteam_jj.JjError("neither JJ_CONFIG nor CODETEAM_MANIFEST is set, so no team jj config was found")
    manifest = Path(environ["CODETEAM_MANIFEST"]).resolve()
    try:
        m = tomllib.loads(manifest.read_text())
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise codeteam_jj.JjError(f"cannot read the manifest CODETEAM_MANIFEST={manifest}: {error}") from error
    # The team folder as bin/codeteam-land's Team.root computes it; its land/ folder holds the jj config.
    root = Path(os.path.expanduser(m.get("worktree_root") or f"~/devlop/team-{manifest.stem}")).resolve()
    config = root / "land" / "jj-config.toml"
    if not config.is_file():
        raise codeteam_jj.JjError(f"no team jj config at {config} (codeteam-land writes it)")
    return config
