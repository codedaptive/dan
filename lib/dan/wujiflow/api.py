"""A team's history operations. Each method receives the same explicit port bundle."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partialmethod
from pathlib import Path

from dan.manifest.reader import team_history
from dan.model.errors import JjError
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.git import GitCheckout, HistoryGit
from dan.ports.proc import Proc
from dan.ports.wuji import Wuji


@dataclass
class Workflow:
    git: HistoryGit
    checkout: GitCheckout
    wuji: Wuji
    files: Files
    clock: Clock
    proc: Proc
    manifest: Callable[[], str]
    holder: Callable[[], tuple[int, str]]
    codeteam_home: Path
    env: Mapping[str, str]

    from .coverage import (
        commit_files,
        narrow_folder,
        refresh_with,
        release_folder,
        save_paths,
        uncovered_paths,
        widen_folder,
        widen_for_run,
    )
    from .folders import add_request_folder, add_zone_folder, fix_folder, remove_folder
    from .landing import land, publish, reset_integration, would_merge
    from .moves import move_zones
    from .receipts import join, settle_receipts, squash_settled
    from .revisions import (
        commit_of,
        current_commit,
        file_list,
        fix_diff,
        resolve_revision,
        show,
        squash_by_change,
        squash_out,
        unchanged_since,
    )
    from .setup import setup_repo
    from .squashes import fold_fix, rework, squash, withdraw
    from .state import (
        exclusive,
        is_file,
        record_commit,
        squash_recorded,
        zit_lock,
        zone_file,
    )

    try_exclusive = partialmethod(exclusive, wait=False)
    zit_try_lock = partialmethod(zit_lock, wait=False)

    def history(self, manifest: str | None = None) -> str:
        """Check the selected manifest on each operation, including changes made after startup."""
        path = self.files.expanduser((self.manifest() if manifest is None else manifest) or "")
        if not path:
            return "ccwuji"
        try:
            team = self.files.read_manifest(path)
        except (OSError, ValueError) as error:
            raise JjError(f"cannot read the manifest CODETEAM_MANIFEST={path}: {error}") from error
        return team_history(team, path)
