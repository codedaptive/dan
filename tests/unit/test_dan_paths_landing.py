# codechi:test zut
from dan.paths.landing import QUEUE_RUN_LOG


def test_queue_run_log() -> None:
    assert QUEUE_RUN_LOG == "queue-run.log"
