#!/opt/homebrew/bin/python3 -u
"""Promotion and intent recovery against real Git refs."""
import contextlib
import importlib
import io
import json
import tempfile
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# The test calls its repo builder setup(), so the shared module is bound as shared.
shared = importlib.import_module("land-v55-setup")
cl = shared.load_entry("cl_promote_stale")
git = shared.git_out
setup = partial(shared.promote_repo, cl)


def test_promote_stale_resume():
    failed = []
    for row in ("new-hash", "plain-stuck", "interrupted", "interrupted-same-hash", "fresh-stuck", "fresh-short-hash"):
        try:
            with tempfile.TemporaryDirectory() as tmp:
                fresh = row in ("fresh-stuck", "fresh-short-hash")
                team, path, C, old, H = setup(Path(tmp), row in ("new-hash", "plain-stuck", "fresh-stuck"), fresh)
                before = None if fresh else path.read_bytes()
                requested = C[:10] if row in ("interrupted-same-hash", "fresh-short-hash") else C if fresh else H if row == "new-hash" else None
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
                    if row == "fresh-short-hash":
                        assert git(team.repo, "rev-parse", "main") == C
        except (Exception, SystemExit) as exc:
            failed.append(row)
            print(f"FAIL {row}: {type(exc).__name__}: {exc}")
        else:
            print(f"PASS {row}")
    assert not failed, f"failed rows: {', '.join(failed)}"


if __name__ == "__main__":
    test_promote_stale_resume()
