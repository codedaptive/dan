"""Shared pytest plugin for Dan's test suites."""

KIND = "testing"


def shared_files(tmp_path):
    """Isolate a rule's working directory and home in the same fake filesystem."""
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles

    return FakeFiles(tmp_path, clock=FakeClock(), home=tmp_path)
