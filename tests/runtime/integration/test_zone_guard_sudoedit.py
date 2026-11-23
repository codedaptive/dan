import importlib
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile

import pytest


@pytest.fixture
def guard(monkeypatch, request):
    base = tempfile.TemporaryDirectory(prefix="zone-guard-", dir="/private/tmp")
    request.addfinalizer(base.cleanup)
    home = Path(base.name).resolve()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "GIT_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(home))
    team = home / "devlop/team-x"
    wt = team / "workcrews/AKit/repo-AKit"
    team_json = team / "team/team.json"
    team_json.parent.mkdir(parents=True)
    team_json.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"},
        "BKit": {"path": "packages/kits/BKit"},
    }}))
    a = wt / "packages/kits/AKit/app"
    b = wt / "packages/kits/BKit/app"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    monkeypatch.setenv("CODETEAM_ZONE", "packages/kits/AKit")
    monkeypatch.setenv("CODETEAM_SESSION", "AKit")
    monkeypatch.setenv("CODETEAM_SWT", str(wt))
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            monkeypatch.delitem(sys.modules, name)
    decide = importlib.import_module("zone_guard.decide").decide
    yield decide, a, b
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            sys.modules.pop(name, None)


@pytest.mark.parametrize("command,refused", [
    pytest.param("sudo -e {af}", None, id="sudo-edit-inside"),
    pytest.param("sudo -u bob -e {af}", None, id="sudo-user-edit-inside"),
    pytest.param("sudoedit {af}", None, id="sudoedit-inside"),
    pytest.param("sudo -e {bf}", "f", id="sudo-edit-outside"),
    pytest.param("sudo -u bob -e {bf}", "f", id="sudo-user-edit-outside"),
    pytest.param("sudoedit {bf}", "f", id="sudoedit-outside"),
    pytest.param("sudo -e {af} {bg}", "g", id="sudo-edit-multiple"),
    pytest.param("sudoedit {af} {bg}", "g", id="sudoedit-multiple"),
    pytest.param("sudo -Ee {bf}", "f", id="sudo-combined-Ee"),
    pytest.param("sudo -eu bob {bf}", "f", id="sudo-combined-eu"),
    pytest.param("sudo --edit {bf}", "f", id="sudo-long-edit"),
    pytest.param("sudo -e -- {bf}", "f", id="sudo-edit-end-options"),
    pytest.param("sudo --user=bob -e {bf}", "f", id="sudo-user-equals-edit"),
    pytest.param("sudoedit -u bob {bf}", "f", id="sudoedit-user"),
    pytest.param("sudo -e -- -x", None, id="sudo-edit-dash-inside"),
    pytest.param("sudo -D {b} -e -- -x", "-x", id="sudo-chdir-edit-dash-outside"),
    pytest.param("env -C {b} sudo -e -- -x", "-x", id="env-chdir-sudo-edit-dash-outside"),
    pytest.param("cd {b} && sudo -e -- -x", "-x", id="cd-sudo-edit-dash-outside"),
    pytest.param("cd {b} && sudoedit -- -x", "-x", id="cd-sudoedit-dash-outside"),
    pytest.param("sudoedit -- -x/../../../BKit/app/f", "f", id="sudoedit-dash-traversal"),
    pytest.param("sudo --ed {bf}", "f", id="sudo-edit-prefix-outside"),
    pytest.param("sudo --us bob -e {bf}", "f", id="sudo-user-prefix-outside"),
    pytest.param("sudo --ed {af}", None, id="sudo-edit-prefix-inside"),
    pytest.param("sudo -a bsd -e {bf}", "f", id="sudo-auth-type-short-outside"),
    pytest.param("sudo -c staff -e {bf}", "f", id="sudo-login-class-short-outside"),
    pytest.param("sudo --auth-type bsd -e {bf}", "f", id="sudo-auth-type-long-outside"),
    pytest.param("sudo --login-class staff -e {bf}", "f", id="sudo-login-class-long-outside"),
    pytest.param("rm -- -x/../../../BKit/app/f", "f", id="dashfiles-rm-traversal"),
    pytest.param("rm -- -x", None, id="dashfiles-rm-inside"),
    pytest.param("cd {b} && rm -f -- {af}", None, id="dashfiles-rm-option"),
    pytest.param("touch -- -x/../../../BKit/app/f", "f", id="dashfiles-touch-traversal"),
    pytest.param("touch -- -x", None, id="dashfiles-touch-inside"),
    pytest.param("cd {b} && touch -c -- {af}", None, id="dashfiles-touch-option"),
    pytest.param("truncate -- -x/../../../BKit/app/f", "f", id="dashfiles-truncate-traversal"),
    pytest.param("truncate -- -x", None, id="dashfiles-truncate-inside"),
    pytest.param("cd {b} && truncate -c -- {af}", None, id="dashfiles-truncate-option"),
    pytest.param("unlink -- -x/../../../BKit/app/f", "f", id="dashfiles-unlink-traversal"),
    pytest.param("unlink -- -x", None, id="dashfiles-unlink-inside"),
    pytest.param("patch -- -x/../../../BKit/app/f", "f", id="dashfiles-patch-traversal"),
    pytest.param("patch -- -x", None, id="dashfiles-patch-inside"),
    pytest.param("cd {b} && patch -f -- {af}", None, id="dashfiles-patch-option"),
    pytest.param("patch -o{bf} {af}", "f", id="dashfiles-patch-short-output"),
    pytest.param("patch -o -x/../../../BKit/app/f {af}", "f", id="dashfiles-patch-output-dash"),
    pytest.param("patch --output={bf} {af}", "f", id="dashfiles-patch-long-output"),
    pytest.param("patch --out={bf} {af}", "f", id="dashfiles-patch-prefix-output"),
    pytest.param("patch {af} --output={bf}", "f", id="dashfiles-patch-output-after"),
    pytest.param("patch -i{bf} {af}", "f", id="dashfiles-patch-short-input"),
    pytest.param("patch --input={bf} {af}", "f", id="dashfiles-patch-long-input"),
    pytest.param("patch -r{bf} {af}", "f", id="dashfiles-patch-reject"),
    pytest.param("patch -d {b} f", "f", id="dashfiles-patch-directory"),
    pytest.param("patch -d {b} -- -x", "-x", id="dashfiles-patch-directory-dash"),
    pytest.param("patch -d -x/../../../BKit/app f", "f", id="dashfiles-patch-directory-dash-value"),
    pytest.param("patch -d {b} -d . f", "f", id="dashfiles-patch-directory-chain"),
    pytest.param("patch -d ../../BKit -d app f", "f", id="dashfiles-patch-directory-relative-chain"),
    pytest.param("patch -d {b} -p 1", "", id="dashfiles-patch-directory-no-file"),
    pytest.param("patch -Y ../../BKit/app/ {af}", "", id="dashfiles-patch-basename-prefix"),
    pytest.param("patch -Y ../BKit/app/ ../f", "f", id="dashfiles-patch-basename-prefix-from-file"),
    pytest.param("patch -B ../../BKit/ap p/f", "f", id="dashfiles-patch-prefix-from-file"),
    pytest.param("patch -b -B x -Y ../../BKit/app/ -z /../../../AKit/app/g f", "f", id="dashfiles-patch-prefix-ignores-suffix"),
    pytest.param("patch -b -B ../../BKit/app/ Cargo.lock", "Cargo.lock.orig", id="dashfiles-patch-prefix-lockfile-backup"),
    pytest.param("cd {b} && patch -r /dev/null -b Cargo.lock", "Cargo.lock.orig", id="dashfiles-patch-default-backup"),
    pytest.param("cd {b} && patch -z /../../../AKit/app/g Cargo.lock", "Cargo.lock.rej", id="dashfiles-patch-default-reject"),
    pytest.param("cd {b} && patch -p 1 -- {af}", None, id="dashfiles-patch-strip"),
    pytest.param("cd {b} && patch --quoting-style shell {af}", None, id="dashfiles-patch-quoting"),
])
def test_sudo_edit_writes(guard, command, refused):
    decide, a, b = guard
    paths = {"a": a, "b": b, "af": a / "f", "bf": b / "f", "bg": b / "g"}
    result = decide("Bash", {"command": command.format(
        **{key: shlex.quote(str(path)) for key, path in paths.items()}
    )}, str(a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        assert str(b / refused) in result


@pytest.mark.parametrize("headers,command,refused", [
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "patch -p0 < {d}", "f", id="stdin-outside"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "patch < {d}", "f", id="stdin-no-strip"),
    pytest.param("--- f\n+++ f\n", "patch -p0 < {d}", None, id="stdin-inside"),
    pytest.param("--- x/../../BKit/app/f\n+++ x/../../BKit/app/f\n", "patch -p0 < {d}", None, id="stdin-strip-zero"),
    pytest.param("--- x/../../BKit/app/f\n+++ x/../../BKit/app/f\n", "patch -p1 < {d}", "f", id="stdin-strip-one"),
    pytest.param("--- f\n+++ f\n", "patch -d {b} -p0 < {d}", "f", id="stdin-dir-outside"),
    pytest.param("--- f\n+++ f\n", "cd {b} && patch -d ../../AKit/app -p0 < {d}", None, id="stdin-dir-inside"),
    pytest.param("--- Cargo.lock\n+++ Cargo.lock\n", "cd {b} && patch -p0 < {d}", "Cargo.lock.orig", id="stdin-lock-backup"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "patch -p0 -i {d}", "f", id="stdin-input-file"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "patch -p0 -i - < {d}", "f", id="stdin-input-dash"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "patch -p0 0< {d}", "f", id="stdin-fd-zero"),
    pytest.param("--- f\n+++ f\n", "cd {b} && cat {d} | patch -p0", "", id="stdin-pipe-outside"),
    pytest.param("--- f\n+++ f\n", "cat {d} | patch -p0", None, id="stdin-pipe-inside"),
    pytest.param("--- f\n+++ f\n", "cd {b} && patch -p0 < {a}/missing.diff", "", id="stdin-missing"),
    pytest.param("--- f\n+++ f\n", "patch -d $VAR {af}", "variable", id="stdin-var-file"),
    pytest.param("--- f\n+++ f\n", "patch -d $VAR -p0 < {d}", "variable", id="stdin-var-diff"),
    pytest.param("--- f\n+++ f\n", "patch <(cat {d}) {bf}", "process", id="stdin-process"),
    pytest.param("  --- ../../BKit/app/f\n  +++ ../../BKit/app/f\n", "patch -p0 < {d}", "f", id="stdin-indented"),
    pytest.param("--- Cargo.lock\n+++ Cargo.lock\n", "cd {b} && patch -z /../../../AKit/app/g -p0 < {d}", "Cargo.lock.rej", id="stdin-lock-reject"),
    pytest.param("--- f\n+++ f\n", "cd {b} && patch -p0 <<EOF\n--- f\n+++ f\nEOF", "", id="stdin-heredoc"),
    pytest.param("--- f\n+++ f\n", "cd {b} && patch -p0 < $VAR", "", id="stdin-var-input"),
    pytest.param("--- x/../../BKit/app/f\n+++ x/../../BKit/app/f\n", "patch -p 1 < {d}", "f", id="stdin-strip-separated"),
    pytest.param("--- {b}/new\n+++ {b}/new\n", "patch -p 0 < {d}", "new", id="stdin-absolute"),
    pytest.param("--- ../../BKit/app/f$1\n+++ ../../BKit/app/f$1\n", "patch -p0 < {d}", "dollar-name", id="stdin-dollar-name"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "bash -c 'patch -p0' < {d}", "f", id="stdin-bash"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "eval 'patch -p0' < {d}", "f", id="stdin-eval"),
    pytest.param("--- f\n+++ f\n@@ -1 +1 @@\n-old\n+new\n--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "patch -p0 {af} < {d}", "f", id="stdin-file-two-listings"),
    pytest.param("--- f\n+++ f\n@@ -1 +1 @@\n-old\n+new\n--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "patch -p0 {af} {d}", "f", id="stdin-patchfile-two-listings"),
    pytest.param("--- ../../BKit/app/f Y/../../../AKit/app/z\n+++ ../../BKit/app/f Y/../../../AKit/app/z\n", "patch -p0 < {d}", "f", id="stdin-name-space"),
    pytest.param("--- x/../../BKit/app/f\n+++ x/../../BKit/app/f\n", "patch -p 1 2>&1 < {d}", "f", id="stdin-strip-stderr-first"),
    pytest.param("--- x/../../BKit/app/f\n+++ x/../../BKit/app/f\n", "patch -p 1 < {d} 2>&1", "f", id="stdin-strip-stderr-last"),
    pytest.param("--- {b}/new\n+++ {b}/new\n", "patch -p 0 < {d} 2>&1", "new", id="stdin-absolute-stderr"),
    pytest.param("--- x/../../BKit/app/f\n+++ x/../../BKit/app/f\n", "patch -p 1 < {d} 2>/dev/null", "f", id="stdin-strip-stderr-file"),
    pytest.param("--- f\x1c/../../../BKit/app/g\n+++ f\x1c/../../../BKit/app/g\n", "patch -p0 < {d}", "g", id="stdin-name-control"),
    pytest.param("--- f\n+++ f\n", "cd {b} && cat {d} | patch -p0 {af}", "", id="stdin-file-pipe"),
    pytest.param("--- f\n+++ f\n", "cd {b} && patch -p0 {af} <<EOF\n--- f\n+++ f\n@@ -1 +1 @@\n-old\n+new\nEOF", "", id="stdin-file-heredoc"),
    pytest.param("--- f\n+++ f\n", "cd {b} && cat {d} | {{ echo; patch -p0 {af}; }}", "", id="stdin-file-pipe-group"),
    pytest.param("--- f\n+++ f\n", "cd {b} && cat {d} | ( echo; patch -p0 {af} )", "", id="stdin-file-pipe-subshell"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "{{ patch -p0; }} < {d}", "f", id="stdin-group-redirect"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "( patch -p0 ) < {d}", "f", id="stdin-subshell-redirect"),
    pytest.param("--- f\n+++ f\n", "{{ patch -p0; }} < {d}", None, id="stdin-group-inside"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "{{ echo; patch -p0 {af}; }} < {d}", "f", id="stdin-group-file"),
    pytest.param("--- {af}\n+++ {af}\n", "cd {b} && ( patch -p0 )| cat < {d}", "", id="stdin-subshell-then-pipe"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "echo }} ; {{ patch -p0; }} < {d}", "f", id="stdin-group-stray-close-before"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "{{ patch -p0; }} < {d} ; echo }}", "f", id="stdin-group-stray-close-after"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "{{ echo }} ; patch -p0 ; }} < {d}", "f", id="stdin-group-brace-word"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "{{ patch -p0; }} 2>&1 < {d}", "f", id="stdin-group-stderr"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "( patch -p0 ) 2>&1 < {d}", "f", id="stdin-subshell-stderr"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", '( patch -p0 ; echo ")" ) < {d}', "f", id="stdin-subshell-quoted-close"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "if true; then {{ patch -p0; }} < {d}; fi", "f", id="stdin-then-group"),
])
def test_patch_reads_diff(guard, headers, command, refused):
    decide, a, b = guard
    diff = Path(os.environ["HOME"]) / "input.diff"
    paths = {"a": a, "b": b, "af": a / "f", "bf": b / "f", "d": diff}
    hunk = "  @@ -1 +1 @@\n  -old\n  +new\n" if headers.startswith("  ") else "@@ -1 +1 @@\n-old\n+new\n"
    diff.write_text(headers.format(**paths) + hunk)
    result = decide("Bash", {"command": command.format(
        **{key: shlex.quote(str(path)) for key, path in paths.items()}
    )}, str(a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        if refused == "variable":
            assert "unknown folder" in result
        elif refused == "process":
            assert "process substitution" in result
        elif refused == "dollar-name":
            assert "f$1" in result
        else:
            assert str(b / refused) in result
