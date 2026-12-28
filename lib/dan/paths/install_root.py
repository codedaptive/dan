from __future__ import annotations

from collections.abc import Callable, Mapping

from .env_name import env_name

DEFAULT = "~/devlop/team-dan/design/dan"


def install_root(env: Mapping[str, str], expand: Callable[[str], str]) -> str:
    configured = env.get(env_name("CODETEAM_INSTALL_ROOT"), "")
    return str(expand(configured if configured.strip() else DEFAULT))
