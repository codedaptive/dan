#!/usr/bin/env python3
"""The queued-second-member refusal case, moved from tests/unit/land-v52-sets.py by rule 11 (Nagatha review #6548):
team() makes a real mkdtemp and the case writes a real queue JSON, so it is an integration test."""
import importlib.machinery
import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_sets_queued", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader("cl_sets_queued", loader)
cl = importlib.util.module_from_spec(spec)
with patch("subprocess.run", return_value=SimpleNamespace(stdout="")):
    loader.exec_module(cl)

# These stage fixtures represent teams that have already moved over.
cl.v54_unmoved = Mock(return_value=False)


def team(cfg=None, env=None):
    obj = Mock()
    obj.cfg = cfg or {}
    obj.m = {"env": env or {}}
    obj.c.side_effect = lambda key, default: obj.cfg.get(key, default)
    obj.zones = {"A": ["a", "shared"], "B": ["b", "shared"]}
    obj.root = Path("/team")
    obj.repo = Path("/repo")
    obj.integration = "integration"
    obj.landing = "landing"
    obj.lab = False
    obj.manifest = Path("/team.toml")
    obj.dir = Path(tempfile.mkdtemp(prefix="land-set-unit-"))
    for name in ("queue", "reviews", "wo"):
        (obj.dir / name).mkdir()
    return obj


class Sets(unittest.TestCase):
    def test_land_queued_second_member_refused(self):
        obj = team()
        queued = obj.dir / "queue" / "two.json"
        queued.write_text(json.dumps({"wo": "two", "wos": ["two"], "tip": "t"}))
        with patch.object(cl, "entry_path", side_effect=lambda t, w: queued if w == "two" else None), \
                patch.object(cl, "lane_branch_head", return_value=None), redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as ex:
            cl.cmd_land(obj, SimpleNamespace(wo="one", with_=["two"], untested=False))
        self.assertEqual(ex.exception.code, 5)
        self.assertIn("two is already queued", err.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
