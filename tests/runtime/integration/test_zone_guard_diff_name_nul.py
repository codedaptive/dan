import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

import pytest


NUL_MESSAGE = "a diff header name holding a NUL byte"


@pytest.mark.parametrize("command,old,new,expected,expected_message", [
    pytest.param("patch -p0 <", b"f\0x", b"f\0x", 2, NUL_MESSAGE, id="patch-raw-nul"),
    pytest.param("git apply", b'"a/f\\000x"', b'"b/f\\000x"', 2, NUL_MESSAGE, id="git-quoted-nul"),
    pytest.param("git apply", b"a/f\0x", b"b/f\0x", 2, NUL_MESSAGE, id="git-raw-nul"),
    pytest.param("patch -p1 <", b"x\0/f", b"x\0/f", 2, NUL_MESSAGE, id="patch-stripped-nul"),
    pytest.param("git apply", b"a\0/f", b"b\0/f", 2, NUL_MESSAGE, id="git-stripped-nul"),
    pytest.param("git apply", b"diff --git a\0/x b/x\nsimilarity index 100%\nrename from x\nrename to x\n",
                 None, 2, NUL_MESSAGE, id="git-diff-header-a-side-nul"),
    pytest.param("git apply", b'diff --git "a/f\\000x" b/x\nsimilarity index 100%\nrename from x\nrename to x\n',
                 None, 2, NUL_MESSAGE, id="git-diff-header-quoted-a-side-nul"),
    pytest.param("patch -p0 <", b"f", b"f", 0, None, id="patch-inside"),
    pytest.param("git apply", b"a/f", b"b/f", 0, None, id="git-inside"),
    pytest.param("patch -p0 <", b"../../BKit/app/f", b"../../BKit/app/f", 2, None, id="patch-outside-control"),
    pytest.param("git apply", b"a/../../BKit/app/f", b"b/../../BKit/app/f", 2, None, id="git-outside-control"),
])
def test_diff_header_names(command, old, new, expected, expected_message):
    with tempfile.TemporaryDirectory(prefix="zone-guard-nul-", dir="/private/tmp") as directory:
        home = Path(directory).resolve()
        team = home / "devlop/team-x"
        worktree = team / "workcrews/AKit/repo-AKit"
        zone = worktree / "packages/kits/AKit/app"
        other = worktree / "packages/kits/BKit/app"
        zone.mkdir(parents=True)
        other.mkdir(parents=True)
        (zone / "f").write_text("old\n")
        (other / "f").write_text("old\n")
        manifest = team / "team/team.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps({"lanes": {
            "AKit": {"path": "packages/kits/AKit"},
            "BKit": {"path": "packages/kits/BKit"},
        }}))
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "CT_", "GIT_"))}
        env.update({"HOME": str(home), "CODETEAM_ZONE": "packages/kits/AKit",
                    "CODETEAM_SESSION": "AKit", "CODETEAM_SWT": str(worktree),
                    "GIT_CEILING_DIRECTORIES": str(worktree.parent)})
        subprocess.run(["git", "init", "-q", str(worktree)], env=env, check=True,
                       capture_output=True, timeout=30)
        subprocess.run(["git", "-C", str(worktree), "add", "packages"], env=env, check=True,
                       capture_output=True, timeout=30)
        diff = home / "change.diff"
        diff.write_bytes(old if new is None else
                         b"--- " + old + b"\n+++ " + new + b"\n@@ -1 +1 @@\n-old\n+new\n")
        hook = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"
        result = subprocess.run(
            ["/opt/homebrew/bin/python3", str(hook), "pretool"],
            input=json.dumps({"tool_name": "Bash", "tool_input": {
                "command": f"{command} {shlex.quote(str(diff))}"}, "cwd": str(zone)}),
            env=env, capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == expected, result.stderr
        if expected_message is not None:
            assert expected_message in result.stderr
            assert str(diff) in result.stderr


@pytest.mark.parametrize("tool,field,value,expected,nul", [
    pytest.param("Bash", "command", 'echo x > "{zone}/f\0x"', 2, True, id="redirect-nul"),
    pytest.param("Bash", "command", 'echo x > "{zone}/f"', 0, False, id="redirect-inside"),
    pytest.param("Bash", "command", 'echo x > "{other}/f"', 2, False, id="redirect-outside"),
    pytest.param("Edit", "file_path", "{zone}/f\0x", 2, True, id="edit-nul"),
    pytest.param("Edit", "file_path", "{zone}/f", 0, False, id="edit-inside"),
    pytest.param("Edit", "file_path", "{other}/f", 2, False, id="edit-outside"),
    pytest.param("Bash", "command", 'cd "{zone}/a\0b" && echo x > f', 2, True, id="cd-nul"),
    pytest.param("Bash", "command", 'cd "{zone}/a" && echo x > f', 0, False, id="cd-inside"),
    pytest.param("Bash", "command", 'cd "{other}" && echo x > f', 2, False, id="cd-outside"),
    pytest.param("Bash", "command", 'cd "$X" && echo x > "~a\0b"', 2, True, id="redirect-tilde-nul"),
    pytest.param("Bash", "command", "make DIR=x\0y help", 2, True, id="make-dir-nul"),
    pytest.param("Bash", "command", "eval " * 300 + 'echo x > "{zone}/f"', 2, True, id="eval-too-deep"),
    pytest.param("Bash", "command", "eval " * 3 + 'echo x > "{zone}/f"', 0, False, id="eval-inside"),
])
def test_unreadable_nul_paths(tool, field, value, expected, nul):
    with tempfile.TemporaryDirectory(prefix="zone-guard-path-nul-", dir="/private/tmp") as directory:
        home = Path(directory).resolve()
        team = home / "devlop/team-x"
        worktree = team / "workcrews/AKit/repo-AKit"
        zone = worktree / "packages/kits/AKit/app"
        other = worktree / "packages/kits/BKit/app"
        (zone / "a").mkdir(parents=True)
        other.mkdir(parents=True)
        (zone / "f").write_text("old\n")
        (zone / "a/f").write_text("old\n")
        (other / "f").write_text("old\n")
        manifest = team / "team/team.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps({"lanes": {
            "AKit": {"path": "packages/kits/AKit"},
            "BKit": {"path": "packages/kits/BKit"},
        }}))
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "CT_", "GIT_"))}
        env.update({"HOME": str(home), "CODETEAM_ZONE": "packages/kits/AKit",
                    "CODETEAM_SESSION": "AKit", "CODETEAM_SWT": str(worktree),
                    "GIT_CEILING_DIRECTORIES": str(worktree.parent)})
        subprocess.run(["git", "init", "-q", str(worktree)], env=env, check=True,
                       capture_output=True, timeout=30)
        subprocess.run(["git", "-C", str(worktree), "add", "packages"], env=env, check=True,
                       capture_output=True, timeout=30)
        hook = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"
        result = subprocess.run(
            ["/opt/homebrew/bin/python3", str(hook), "pretool"],
            input=json.dumps({"tool_name": tool, "tool_input": {
                field: value.format(zone=zone, other=other)}, "cwd": str(zone)}),
            env=env, capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == expected, result.stderr
        if nul:
            assert "cannot read the" in result.stderr
