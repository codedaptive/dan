#!/opt/homebrew/bin/python3 -u
"""v5.4's docs stamp on landing: queued without waiting, and no stamp-name map when docs are off; git and notices are faked."""
import datetime
import re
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
loader = importlib.machinery.SourceFileLoader("cl_v54", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team_at(root):
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                        'guard = "Kong"\n[[assistants]]\nname = "Perkins"\n'
                        '[[lanes]]\nname = "A"\npath = "A"\n[[lanes]]\nname = "B"\npath = "B"\n'
                        '[[lanes]]\nname = "C"\npath = "C"\n[land]\norchestrator = "Skippy"\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    return team


def test_a6_docs_stamp_queued_on_landing_without_waiting():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); team.cfg.update(docs={"enabled": True}, seed_index=False)
        (team.dir / "docs-pending.jsonl").write_text(json.dumps({"wo": "w", "hash": "M", "time": "now", "docs": {"A.md": "minor"}, "entry": "change"}) + "\n")
        h = "abcdef0123456789abcdef0123456789abcdef01"
        refs = {"integration": "1111111111111111111111111111111111111111",
                "landing": "2222222222222222222222222222222222222222",
                "B": "0000000000000000000000000000000000000001", h: h}
        heads = {}; cut_bases = []; messages = []
        def git(repo, *args, **kw):
            if args[:2] == ("worktree", "add"):
                tree = Path(args[-2]); tree.mkdir(parents=True)
                heads[tree] = refs[args[-1].removeprefix("refs/heads/")]
                cut_bases.append(heads[tree])
                (tree / "A.md").write_text("---\nversion: 1.0.0\n---\n# A\n")
            if args[0] == "commit":
                messages.append(args[args.index("-m") + 1])
                heads[Path(repo)] = "3333333333333333333333333333333333333333"
            return SimpleNamespace(returncode=0, stdout="---\nversion: 1.0.0\n---\n# A\n" if args[0] == "show" else "", stderr="")
        def out(repo, *args):
            if args[0] == "status": return "dirty"
            if args == ("rev-parse", "HEAD"): return heads[Path(repo)]
            return refs[args[-1].removeprefix("refs/heads/")]
        date = SimpleNamespace(date=SimpleNamespace(today=Mock(return_value=datetime.date(2026, 11, 20))),
                               datetime=datetime.datetime, timedelta=datetime.timedelta, timezone=datetime.timezone)
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
                patch.object(cl, "dt", date), patch.object(cl, "spawn") as spawn, \
                patch.object(cl, "cmd_land") as land, patch.object(cl, "land_entry") as immediate:
            name = cl.stamp_docs(team, h, "B")
        assert cut_bases == ["1111111111111111111111111111111111111111"]
        assert name == "docs-stamp-2026-11-20-1"
        assert team.wo("docs-stamp-2026-11-20-1")["base"] == "1111111111111111111111111111111111111111"
        assert team.wo("docs-stamp-2026-11-20-1")["made_by"] == "codeteam-land"
        assert messages[0].splitlines()[0] == "docs: versions, dates and changelog entries for promotion 2026-11-20-1 (1 work order)"
        assert not re.search(r"[0-9a-f]{7,}", messages[0])
        assert messages[0].endswith("\n\nMade-By: codeteam-land")
        assert "land docs-stamp-2026-11-20-1" in spawn.call_args.args[0]
        land.assert_not_called(); immediate.assert_not_called()


def test_docs_disabled_does_not_create_stamp_name_map():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); team.cfg["docs"] = {"enabled": False}
        assert cl.stamp_docs(team, "abcdef0123456789abcdef0123456789abcdef01", "B") is None
        assert not (team.dir / "docs-stamp-names.json").exists()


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
