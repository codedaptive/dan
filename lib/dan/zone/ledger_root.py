"""The folder the ledger is read from and written to."""
from pathlib import Path

from dan.model.errors import GitError
from dan.paths.env_name import env_name


def ledger_root(*, ports) -> Path:
    named = ports.env.get(env_name("CODETEAM_LEDGER_ROOT"), "").strip()
    if named:
        return Path(ports.expand(named))
    try:
        return Path(ports.git.root(str(ports.cwd)))
    except GitError:
        return ports.cwd
