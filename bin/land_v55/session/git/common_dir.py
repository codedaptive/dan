from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def common_dir(path) -> Path:
    return host.Path(host.out(path, "rev-parse", "--path-format=absolute", "--git-common-dir"))
