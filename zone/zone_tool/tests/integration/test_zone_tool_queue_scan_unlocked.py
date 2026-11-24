"""Queue scans leave the job lock available to other clients."""
import json

import pytest

from zone_tool.claim_fallback import claim_fallback
from zone_tool.enqueue import enqueue


@pytest.mark.parametrize("operation,rival", [
    ("enqueue", False),
    ("claim_fallback", False),
    ("claim_fallback", True),
])
def test_queue_scan_does_not_hold_lock(tmp_path, held_queue, held_scan, lock_free, operation, rival):
    q, job, fifo = held_queue(operation, rival)
    if operation == "enqueue":
        call = (enqueue, q, dict(job, ticket="new"), True)
    else:
        call = (claim_fallback, q, "queued", "test", tmp_path / "record")

    with held_scan(fifo, *call) as scan:
        assert lock_free(q), "queue lock was held while scanning"
        if rival:
            fifo.unlink()
            (q / "other.json").write_text(json.dumps(dict(job, ticket="other")))
            assert claim_fallback(q, "other", "test", tmp_path / "record") is True
    result = scan["result"]

    if operation == "enqueue":
        assert result == ("queued", False)
        assert not (q / "new.json").exists()
    else:
        assert result is None
        assert json.loads((q / "queued.json").read_text())["state"] == "queued"
