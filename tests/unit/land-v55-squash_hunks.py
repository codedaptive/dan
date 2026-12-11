"""New-side hunk ranges in a squash diff."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_squash_hunks", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_add_modify_and_delete_hunks_use_new_side(monkeypatch):
    diff = """diff --git a/app/a.py b/app/a.py
--- a/app/a.py
+++ b/app/a.py
@@ -2,0 +3,2 @@
+one
+two
@@ -8 +10 @@
-old
+new
diff --git a/lib/b.py b/lib/b.py
--- a/lib/b.py
+++ b/lib/b.py
@@ -4,2 +3,0 @@
-gone
-gone too
"""
    out = Mock(return_value=diff)
    monkeypatch.setattr(cl, "out", out)
    team = SimpleNamespace(repo=Path("/repo"))
    assert cl.squash_hunks(team, "COMMIT") == {"app/a.py": [(3, 4), (10, 10)], "lib/b.py": [(3, 3)]}
    assert "-U0" in out.call_args.args and "COMMIT^" in out.call_args.args and "COMMIT" in out.call_args.args


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
