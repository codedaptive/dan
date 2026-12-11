from __future__ import annotations

host: object  # set by bind in land_v55/session/__init__.py; this file reads none of it


def swept_request_backup(b: str, backups: dict, req_finished) -> bool:
    """Whether branch b is a request's refs/backup/req/... copy that goes from GitHub alone: its request is finished.
    req_finished is None outside [land] v55, where no request copy goes."""
    return req_finished is not None and b.startswith("req/") and b in backups and req_finished(b)
