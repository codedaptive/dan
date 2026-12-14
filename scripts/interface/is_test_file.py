"""Whether a tracked file is a test or test setup, whose literals are no part of a lane's interface."""
from pathlib import PurePosixPath


def is_test_file(rel: str) -> bool:
    """test_*.py, *_test.py, conftest.py, or a test or shared fixture folder."""
    path = PurePosixPath(rel)
    return (rel.startswith("lib/dan/testing/") or path.name.startswith("test_") or path.name.endswith("_test.py")
            or path.name == "conftest.py" or any(part in ("tests", "test") for part in path.parts[:-1]))
