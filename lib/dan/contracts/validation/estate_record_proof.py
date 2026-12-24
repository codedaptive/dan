import pytest


def estate_record_proof(record: object) -> None:
    if not isinstance(record, dict):
        pytest.fail("Expected a scratch estate metadata object")
    for key in record:
        if not isinstance(key, str) or key.lower() in {"id", "estate_id", "estateid"}:
            pytest.fail(f"Unexpected scratch estate metadata key: {key!r}")
