from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _build_dirs(path: Path):
    for name in host.BUILD_DIRS:
        for d in [path / name, *path.glob(f"*/*/{name}"), *path.glob(f"*/*/*/{name}"), *path.glob(f"*/{name}")]:
            if d.is_dir() and not d.is_symlink():
                yield d
