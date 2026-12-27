from collections.abc import Mapping
from types import SimpleNamespace

from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.ports.files import Files
from dan.zone.configured_manifest import configured_manifest


def wait_bound(environ: Mapping[str, str], *, files: Files) -> float:
    view = SimpleNamespace(files=files, expand=files.expanduser)
    return lock_wait_deadline(configured_manifest(environ, ports=view) or {})
