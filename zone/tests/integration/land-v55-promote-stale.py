#!/opt/homebrew/bin/python3 -u
"""Promotion intent recovery against real Git refs."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_promote_stale", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def setup(root, divergent, fresh=False):
    repo = root / "repo"
    repo.mkdir()
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n[land]\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "commit", "-q", "--allow-empty", "-m", "base0")
    git(repo, "branch", "integration")
    if divergent:
        git(repo, "checkout", "-q", "integration")
        git(repo, "commit", "-q", "--allow-empty", "-m", "Bob commit")
        git(repo, "checkout", "-q", "main")
    old = git(repo, "rev-parse", "integration")
    if fresh:
        base = git(repo, "rev-parse", "main")
        C = git(repo, "commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "landing C")
        git(repo, "branch", "landing", C)
        (team.dir / "validation-results.jsonl").write_text(json.dumps({"commit": C, "result": "pass", "tests": []}) + "\n")
    else:
        git(repo, "commit", "-q", "--allow-empty", "-m", "landing C")
        C = git(repo, "rev-parse", "main")
    H = git(repo, "commit-tree", f"{C}^{{tree}}", "-p", C, "-m", "landing H")
    path = team.dir / "promote.json"
    if not fresh:
        path.write_text(json.dumps({"C": C, "old_integration": old, "time": "t"}))
    return team, path, C, old, H


def test_promote_stale_resume():
    failed = []
    for row in ("new-hash", "plain-stuck", "interrupted", "interrupted-same-hash", "fresh-stuck"):
        try:
            with tempfile.TemporaryDirectory() as tmp:
                fresh = row == "fresh-stuck"
                team, path, C, old, H = setup(Path(tmp), row in ("new-hash", "plain-stuck") or fresh, fresh)
                before = None if fresh else path.read_bytes()
                requested = C if fresh else H if row == "new-hash" else C[:10] if row == "interrupted-same-hash" else None
                stderr = io.StringIO()
                with patch.object(cl, "after_promote"), patch.object(cl, "promoted_notices"), \
                        patch.object(cl, "promotion_stamp"), contextlib.redirect_stderr(stderr):
                    if row in ("new-hash", "plain-stuck", "fresh-stuck"):
                        try:
                            cl.cmd_promote(team, SimpleNamespace(hash=requested))
                        except SystemExit as exc:
                            assert exc.code == 5, f"expected refusal 5, got {exc.code}"
                        else:
                            raise AssertionError("expected refusal")
                    else:
                        assert cl.cmd_promote(team, SimpleNamespace(hash=requested)) == C
                if row in ("new-hash", "plain-stuck", "fresh-stuck"):
                    message = stderr.getvalue()
                    assert str(path) in message, f"missing intent path in {message!r}"
                    assert C[:10] in message, f"missing C in {message!r}"
                    assert old[:10] in message, f"missing old integration in {message!r}"
                    if row == "new-hash":
                        assert H[:10] in message, f"missing requested hash in {message!r}"
                    else:
                        assert "sync_integration" in message, f"missing refusing step in {message!r}"
                    if fresh:
                        assert json.loads(path.read_text())["C"] == C
                    else:
                        assert path.read_bytes() == before
                    assert git(team.repo, "rev-parse", "main") == C
                    assert git(team.repo, "rev-parse", "integration") == old
                else:
                    assert not path.exists()
                    assert git(team.repo, "rev-parse", "integration") == C
        except (Exception, SystemExit) as exc:
            failed.append(row)
            print(f"FAIL {row}: {type(exc).__name__}: {exc}")
        else:
            print(f"PASS {row}")
    assert not failed, f"failed rows: {', '.join(failed)}"


if __name__ == "__main__":
    test_promote_stale_resume()
