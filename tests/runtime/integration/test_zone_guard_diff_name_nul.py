# codechi:test rit
import json
import os
from pathlib import Path
import shlex
from types import SimpleNamespace

import pytest

from test_zone_guard_run_hook import run_hook


NUL_MESSAGE = "a diff header name holding a NUL byte"
HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def _build_tree(base, nested):
    """Yield a lane worktree whose packages are added to git: AKit's zone and BKit's, each holding f, and with
    `nested` also AKit's a/f."""
    directory = base
    home = Path(directory).resolve()
    team = home / "devlop/team-x"
    worktree = team / "workcrews/AKit/repo-AKit"
    zone = worktree / "packages/kits/AKit/app"
    other = worktree / "packages/kits/BKit/app"
    zone.mkdir(parents=True)
    other.mkdir(parents=True)
    (zone / "f").write_text("old\n")
    (other / "f").write_text("old\n")
    if nested:
        (zone / "a").mkdir()
        (zone / "a/f").write_text("old\n")
        (zone / "dir$x").mkdir()
    manifest = team / "team/team.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"},
        "BKit": {"path": "packages/kits/BKit"},
    }}))
    tree = SimpleNamespace(home=home, worktree=worktree, zone=zone, other=other)
    (worktree / ".git").mkdir()
    yield tree


def _env(tree):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_"))}
    env.update({"HOME": str(tree.home), "CODETEAM_ZONE": "packages/kits/AKit",
                "CODETEAM_SESSION": "AKit", "CODETEAM_SWT": str(tree.worktree),
                "GIT_CEILING_DIRECTORIES": str(tree.worktree.parent)})
    return env


def _pretool(tree, tool, tool_input):
    """Run the hook's pretool on one call from the zone, after removing the audit log, the one file it writes."""
    (tree.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    return run_hook(HOOK, ("pretool",),
        input=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": str(tree.zone)}),
        env=_env(tree),
    )


@pytest.fixture
def flat_tree(tmp_path):
    yield from _build_tree(tmp_path, nested=False)


@pytest.fixture
def nested_tree(tmp_path):
    yield from _build_tree(tmp_path, nested=True)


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
def test_diff_header_names(flat_tree, command, old, new, expected, expected_message):
    diff = flat_tree.home / "change.diff"
    diff.write_bytes(old if new is None else
                     b"--- " + old + b"\n+++ " + new + b"\n@@ -1 +1 @@\n-old\n+new\n")
    result = _pretool(flat_tree, "Bash", {"command": f"{command} {shlex.quote(str(diff))}"})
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
    pytest.param("Bash", "command", r'cd "{zone}/dir\$x" && echo x > f', 0, False, id="cd-escaped-dollar"),
    pytest.param("Bash", "command", r'env -C "{zone}/dir\$x" touch f', 0, False, id="env-c-escaped-dollar"),
    pytest.param("Bash", "command", r'cd "{other}/a\$b"; touch f',
                 2, False, id="cd-escaped-dollar-outside-new"),
    pytest.param("Bash", "command", r'env -C "{zone}/dir\$x" env -C ../../../BKit/app touch f',
                 2, False, id="env-c-escaped-dollar-then-outside"),
    pytest.param("Bash", "command", 'X="{other}"; cd "$X/.." && echo x > f', 2, False, id="cd-expanded-outside"),
    pytest.param("Bash", "command", 'cd "{other}" && echo x > f', 2, False, id="cd-outside"),
    pytest.param("Bash", "command", 'cd "$X" && echo x > "~a\0b"', 2, True, id="redirect-tilde-nul"),
    pytest.param("Bash", "command", "make DIR=x\0y help", 2, True, id="make-dir-nul"),
    pytest.param("Bash", "command", "eval " * 55 + 'echo x > "{zone}/f"', 2, True, id="eval-too-deep"),
    pytest.param("Bash", "command", "eval " * 3 + 'echo x > "{zone}/f"', 0, False, id="eval-inside"),
])
@pytest.mark.usefixtures("shallow_stack")
def test_unreadable_nul_paths(nested_tree, tool, field, value, expected, nul):
    """The depth boundary needs nested shell parsing through the guard’s refusal limit."""
    result = _pretool(nested_tree, tool, {field: value.format(zone=nested_tree.zone, other=nested_tree.other)})
    assert result.returncode == expected, result.stderr
    if nul:
        assert "cannot read the" in result.stderr
