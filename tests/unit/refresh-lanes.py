#!/opt/homebrew/bin/python3 -u
"""The promote-time lane refresh selects manifests and reports failures."""
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
from codeteam_refresh_lanes import refresh_lanes  # noqa: E402


def fixture(tmp):
    repo = Path(tmp) / "repo"
    return repo, repo / "teams" / "sample.toml", repo / "bin" / "codeteam"


def test_refresh_lanes():
    ok = SimpleNamespace(returncode=0, stdout="", stderr="")
    rows = [
        ("changed", ["teams/sample.toml"], ["main"], ok, 1, "command"),
        ("unchanged", ["teams/other.toml"], ["main"], ok, 0, ""),
        ("outside", ["../outside.toml"], ["outside"], ok, 0, ""),
        ("duplicate", ["teams/sample.toml"], ["main", "alias"], ok, 1, ""),
        ("nonzero", ["teams/sample.toml"], ["main"],
         SimpleNamespace(returncode=1, stdout="stdout-tail", stderr="stderr-tail"), None, "nonzero"),
        ("oserror", ["teams/sample.toml"], ["main"], OSError("cannot start"), None, "cannot start"),
        ("timeout", ["teams/sample.toml"], ["main"], subprocess.TimeoutExpired("codeteam", 60), None, "timeout"),
        ("two-successes", ["teams/sample.toml", "teams/other.toml"], ["main", "other"], ok, 2, ""),
    ]
    for case, changed, names, response, count, detail in rows:
        with tempfile.TemporaryDirectory() as tmp:
            repo, manifest, codeteam = fixture(tmp)
            paths = {"main": manifest, "outside": Path(tmp) / "outside.toml",
                     "alias": repo / "teams" / ".." / "teams" / "sample.toml", "other": repo / "teams" / "other.toml"}
            run = Mock(side_effect=response) if isinstance(response, Exception) else Mock(return_value=response)
            messages = refresh_lanes(repo, changed, [paths[name] for name in names], codeteam, run)
            if count is not None:
                assert messages == [] and run.call_count == count, case
            else:
                assert len(messages) == 1 and str(manifest) in messages[0], case
                if detail == "nonzero":
                    assert "stderr-tail" in messages[0] or "stdout-tail" in messages[0], case
                elif detail != "timeout":
                    assert detail in messages[0], case
            if detail == "command":
                assert run.call_args_list == [call([str(codeteam), "sync-lanes", str(manifest)],
                                                   capture_output=True, text=True, timeout=60)], case


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except AssertionError:
                print(f"FAIL {name}")
                raise
            print(f"PASS {name}")
    print("all passed")
