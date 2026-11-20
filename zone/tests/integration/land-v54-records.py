#!/opt/homebrew/bin/python3 -u
"""Landing copies the Stage 2 test records out of the tree before its cleanup removes them."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_v54_records", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team_at(root):
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                        '[[lanes]]\nname = "A"\npath = "A"\n[[assistants]]\nname = "Perkins"\n'
                        '[land]\nseed_index = false\n')
    team = cl.Team(manifest); team.notify = Mock()
    return team


def record(team, wo="w"):
    rec = {"wo": wo, "zone": "A", "tip": "T", "base": "B", "tree": str(team.root / wo),
           "branch": "wo/A/" + wo, "files": ["A/value"]}
    team.save_wo(rec)
    return rec


def test_landing_keeps_stage2_records_before_tree_cleanup():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); rec = record(team)
        tree = Path(rec["tree"]); tree.mkdir()
        source = tree / ".test-record.json"; source.write_text('{"result":"PASS"}')
        rec["stage2"] = [{"step": "tests A", "result": "pass", "seconds": 1, "records": [str(source)]}]
        team.save_wo(rec)
        entry = {"wo": "w", "tip": "T", "base": "B", "zones": ["A"]}

        def cleanup(team, rec, tip):
            source.unlink()

        with patch.object(cl, "git"), patch.object(cl, "cleanup_landing", side_effect=cleanup):
            cl.record_landing_members(team, entry, "OLD", {"w": rec}, [("w", "M")], False)
        kept = team.dir / "stage2-records" / "w" / "00-tests-A-.test-record.json"
        assert kept.exists(), "stage2 record was not retained before cleanup"
        assert kept.read_text() == '{"result":"PASS"}'
        landed = json.loads(team.wo_file("w").with_suffix(".landed.json").read_text())
        logged = json.loads((team.dir / "landed.log").read_text())
        assert landed["stage2"][0]["records"] == [str(kept)]
        assert logged["stage2"][0]["records"] == [str(kept)]


if __name__ == "__main__":
    failed = 0
    for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]:
        try:
            test()
            print(f"  PASS {test.__name__}")
        except (Exception, SystemExit) as exc:
            failed += 1
            print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
