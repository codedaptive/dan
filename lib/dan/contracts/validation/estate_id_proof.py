from uuid import UUID

import pytest


def estate_id_proof(first: object, second: object) -> str:
    if not isinstance(first, str):
        pytest.fail(f"Expected a scratch estate_id string, got {first!r}")
    try:
        UUID(first)
    except ValueError:
        pytest.fail(f"Invalid scratch estate UUID: {first!r}")
    if second != first:
        pytest.fail(f"Scratch estate_id changed from {first} to {second!r}")
    return first
