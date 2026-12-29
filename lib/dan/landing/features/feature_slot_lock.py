from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256

from dan.landing.moves.locks import file_lock
from dan.ports.landing import LandingPorts


@contextmanager
def feature_slot_lock(ports: LandingPorts, parent: str, group: str) -> Iterator[None]:
    """One exclusive lock per (policy store, parent, group), beside the resolved store, so that every team and process
    writing that slot shares it."""
    store = ports.files.resolve(ports.promotion_store)
    ports.files.ensure_folder(store.parent)
    slot = sha256(json.dumps([parent, group]).encode()).hexdigest()
    with file_lock(ports, store.parent / f"{store.name}.slot-{slot}.lock"):
        yield
