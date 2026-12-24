# codechi:test zut
from inspect import signature
from pathlib import Path
from typing import get_type_hints

from dan.ports.scheduler import DocsQueue


def test_docs_queue_docs_is_done_signature():
    assert hasattr(DocsQueue, "docs_is_done")
    assert tuple(signature(DocsQueue.docs_is_done).parameters) == ("self", "team_root", "job_id")
    assert get_type_hints(DocsQueue.docs_is_done) == {"team_root": Path, "job_id": int, "return": bool}
