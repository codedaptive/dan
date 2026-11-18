"""New-side hunk ranges in a squash diff."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_squash_hunks", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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
