"""Puts reviewer-replay/ on sys.path so the tests import the runner library as `rr`, and holds the shared
integration-group marker."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Mark cases that start processes, wait on real time, or open network sockets as integration tests so the default
# group avoids those external dependencies. The marker skips them unless CODETEAM_TEST_GROUP=integration is in
# pytest's environment; zone-tool test-one passes that variable through to the tests it runs.
_integration_only = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)
