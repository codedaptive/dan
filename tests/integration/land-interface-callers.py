#!/opt/homebrew/bin/python3 -u
"""The landing interface keeps calling zones and the incomplete-answer diagnostic."""
import pytest


@pytest.mark.parametrize("truncated", [False, True], ids=["complete", "incomplete"])
def test_interface_changes(truncated, interface_callers):
    found, record, argv = interface_callers(truncated)
    assert found == {"own (A/own.rs:L1-L1)": ["B"]}
    assert argv[-2:] == ["-l", "10000"]
    if truncated:
        error = record.get("interface_error", "")
        # The tool's name is land's cg and no longer leads the text (shared ting-callers); the old prefix still passes.
        assert error.removeprefix("codegraph ").startswith("callers own:")
        assert "incomplete" in error
    else:
        assert "interface_error" not in record


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
