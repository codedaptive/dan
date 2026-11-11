"""jj's environment for a team: the one rule (SPEC v5.5 §11), used by codeteam_jj and the jj wrapper."""

from collections.abc import Mapping
from pathlib import Path


def jj_env(config, environ: Mapping[str, str], config_home: str) -> dict[str, str]:
    """Return a copy of environ with JJ_CONFIG set to config and XDG_CONFIG_HOME to config_home beside it.

    jj keeps each repository's config under XDG_CONFIG_HOME, which JJ_CONFIG does not cover, so pointing it beside
    the team's config keeps every repository's store in one place whoever runs jj (S-6, team/settled.md). It is
    made absolute because jj runs in different folders."""
    config = Path(config)
    return {**environ, "JJ_CONFIG": str(config), "XDG_CONFIG_HOME": str(config.absolute().parent / config_home)}
