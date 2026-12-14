from __future__ import annotations

import sqlite3
from contextlib import closing, suppress
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

host: object


def _start(argv: list[str], **kwargs) -> object | None:
    """The started process, or None when it could not start."""
    try:
        return host.subprocess.Popen(argv, stdout=host.subprocess.DEVNULL, stderr=host.subprocess.DEVNULL,
                                     start_new_session=True, close_fds=True, **kwargs)
    except OSError:
        return None


def _copy_index(source: Path, target: Path) -> None:
    target.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=target) as staging:
        primary = source / "ccting.db"
        databases = [p for p in source.iterdir() if p != primary and p.name.endswith(".db") and p.is_file()]
        databases.append(primary)
        for db in databases:
            with closing(sqlite3.connect(db.absolute().as_uri() + "?mode=ro", uri=True)) as src, \
                    closing(sqlite3.connect(Path(staging) / db.name)) as dst:
                src.backup(dst)
        if (source / ".gitignore").is_file():
            copyfile(source / ".gitignore", target / ".gitignore")
        for db in databases:
            (Path(staging) / db.name).replace(target / db.name)


def seed_folder(team: Team, folder: Path, wait: bool = True) -> None:
    """Seed a missing Ting index from the checkout with synchronous SQLite backups.

    Only when the checkout has no index, start ccting init and optionally wait for it. Seeding is best effort.
    """
    if not team.c("seed_index", True):
        return
    target = folder / ".ccting"
    if (target / "ccting.db").exists():
        return
    repo = getattr(team, "repo", None)
    if repo is not None and (repo / ".ccting" / "ccting.db").is_file():
        with suppress(OSError, sqlite3.Error):
            _copy_index(repo / ".ccting", target)
        return
    with suppress(OSError):
        if host.shutil.which(host.CCTING):
            proc = _start([host.CCTING, "init", str(folder)], stdin=host.subprocess.DEVNULL)
            if wait and proc is not None:
                proc.wait()
