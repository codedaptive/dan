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
    pytest.param("( echo hi )>{bf}", "f", id="a-subshell-redirect"),
    pytest.param("( echo hi )>>{bf}", "f", id="a-subshell-append"),
    pytest.param("( echo hi )>{af}", None, id="a-subshell-redirect-inside"),
    pytest.param("make zone-check DIR={a} # codegraph-checked: radius", None, id="a-mortar-make"),
    pytest.param("rg x | head -5 # codegraph-checked: x; make target search; ; cd ..", None, id="a-mortar-pipe"),
    pytest.param("rm {bf} # codegraph-checked: radius outside the request folder's sparse set; no index there", "f", id="a-apostrophe-outside"),
    pytest.param("rm {af} # codegraph-checked: radius outside the request folder's sparse set; no index there", None, id="a-apostrophe-inside"),
    pytest.param("rm {bf};# it's", "f", id="a-comment-after-semicolon"),
    pytest.param("# it's a note\nrm {bf}", "f", id="a-comment-line"),
    pytest.param("echo '#' > {bf}", "f", id="a-quoted-hash"),
    pytest.param("echo a#b > {bf}", "f", id="a-word-hash"),
    pytest.param("echo ${{x:- #}}; cp {af} {bf}", "f", id="a-comment-in-brace-expansion"),
    pytest.param('echo ${{x:-"}}" #}}; rm {bf}', "f", id="a-comment-quoted-brace"),
    pytest.param("echo ${{x:-'}}' #}}; rm {bf}", "f", id="a-comment-single-quoted-brace"),
    pytest.param("echo ${{x:-y}} # it's; ok\nrm {bf}", "f", id="a-comment-after-expansion"),
    pytest.param("echo ${{x:- y}} # it's; ok\nrm {af}", None, id="a-comment-after-expansion-inside"),
    pytest.param('echo $(echo "a"); rm {bf} # it\'s a note', "message:drop the comment", id="a-unparsed-comment-dollar-paren"),
    pytest.param('echo `echo "a"`; rm {bf} # it\'s', "message:drop the comment", id="a-unparsed-comment-backtick"),
    pytest.param("echo ${{x:-$(date)}}; rm {bf} # it's", "message:drop the comment", id="a-unparsed-comment-brace"),
    pytest.param("rm {bf} <<< x # it's", "message:drop the comment", id="a-unparsed-comment-herestring"),
    pytest.param("echo $'a\\'b' ; rm {bf} # x", "message:drop the comment", id="a-unparsed-comment-ansi-c"),
    pytest.param("rm {bf}; (echo a)# it's", "message:drop the comment", id="a-unparsed-comment-after-paren"),
    pytest.param("echo `#it's\nrm {bf}`", "message:drop the comment", id="a-unparsed-comment-after-backtick"),
    pytest.param('echo $(echo "a"); rm {af} # it\'s a note', "message:drop the comment", id="a-unparsed-comment-inside"),
    pytest.param("echo `date`; rm {bf} # it's", "f", id="a-comment-after-backtick"),
    pytest.param("echo $(date); rm {bf} # it's", "f", id="a-comment-after-dollar-paren"),
    pytest.param("(( 1 #c )); rm {bf}", "f", id="a-comment-arithmetic"),
    pytest.param("echo `echo a #`; rm {bf}", "f", id="a-comment-backtick"),
    pytest.param("cat <<\\EOF\nit's\nEOF\nrm {bf}", "f", id="a-heredoc-backslash"),
    pytest.param("if true; then cp {af} {bf}; fi", "f", id="b-then-cp"),
    pytest.param("do cp {af} {bf}", "f", id="b-do-cp"),
    pytest.param("if true; then time cp {af} {bf}; fi", "f", id="b-then-time"),
    pytest.param("do time -p cp {af} {bf}", "f", id="b-do-time"),
    pytest.param("coproc cp {af} {bf}", "f", id="b-coproc"),
    pytest.param("nocorrect cp {af} {bf}", "f", id="b-nocorrect"),
    pytest.param("noglob cp {af} {bf}", "f", id="b-noglob"),
    pytest.param("repeat 1 cp {af} {bf}", "f", id="b-repeat"),
    pytest.param("if true; then rm {bf}; fi", "f", id="b-then-rm"),
    pytest.param("if false; then :; else rm {bf}; fi", "f", id="b-else"),
    pytest.param("if false; then :; elif rm {bf}; then :; fi", "f", id="b-elif"),
    pytest.param("if rm {bf}; then :; fi", "f", id="b-if"),
    pytest.param("while rm {bf}; do :; done", "f", id="b-while"),
    pytest.param("until rm {bf}; do :; done", "f", id="b-until"),
    pytest.param("for f in x; do rm {bf}; done", "f", id="b-for"),
    pytest.param("if true; then cp {af} {ag}; fi", None, id="b-then-inside"),
    pytest.param("echo x > >(tee {bf})", "f", id="b-process-out"),
    pytest.param("diff {af} <(cp {af} {bf})", "f", id="b-process-in"),
    pytest.param("echo x | patch -p0", "message:patch -i", id="c-pipe-other"),
    pytest.param("echo x | git apply", "message:git apply reading a pipe", id="c-git-apply-pipe"),
    pytest.param("cd {b} && patch -r /dev/null -V t -z /../../../AKit/app/g Cargo.lock", "Cargo.lock.~1~", id="c-patch-numbered"),
])
def test_shell_lines(guard, command, refused):
    decide, a, b = guard
    paths = {"a": a, "b": b, "af": a / "f", "ag": a / "g", "bf": b / "f"}
    result = decide("Bash", {"command": command.format(
        **{key: shlex.quote(str(path)) for key, path in paths.items()}
    )}, str(a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        assert (refused[8:] if refused.startswith("message:") else str(b / refused)) in result


@pytest.mark.parametrize("diff,command,refused", [
    pytest.param("--- ../../../BKit/app/f\n+++ ../../../BKit/app/f\n", "cd sub && if true; then {{ patch -p0; }} < dd; fi", "f", id="a-then-group"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "if true; then patch -p0 < {d}; fi", "f", id="b-then-patch"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | patch -p0", "f", id="b-cat-pipe"),
    pytest.param("--- f\n+++ f\n", "cat {d} | patch -p0", None, id="b-cat-pipe-inside"),
    pytest.param("--- f\n+++ f\n", "cd {b} && cat {d} | patch -p0", "f", id="b-cat-pipe-cd-outside"),
    pytest.param("", "cat {p1} {p2} | patch -p0", "message:patch -i", id="b-cat-split-header"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {di} {d} | patch -p0", "f", id="b-cat-two"),
    pytest.param("--- f\n+++ f\n", "{{ echo; cat {di}; }} | patch -p0", "message:patch -i", id="c-pipe-group"),
    pytest.param("--- a/f\n+++ b/f\n", "cd {b} && git apply {d}", "f", id="c-git-apply-outside"),
    pytest.param("--- a/f\n+++ b/f\n", "git apply {d}", None, id="c-git-apply-inside"),
    pytest.param("--- a/f\n+++ b/f\n", "cd {b} && git apply < {d}", "f", id="c-git-apply-stdin"),
    pytest.param("--- a/f\n+++ b/f\n", "git apply --directory=../../BKit/app {d}", "f", id="c-git-apply-directory"),
    pytest.param("--- a/f\n+++ b/f\n", "git -C {b} apply {d}", "f", id="c-git-apply-C"),
    pytest.param("--- a/f\n+++ b/f\n", 'git -C "$D" apply {d}', "message:git apply in an unknown folder", id="c-git-apply-unknown-folder"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "git -C '' apply -p0 {d}", "f", id="c-git-apply-empty-C"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "git apply -p0 {d}", "f", id="c-git-apply-p0"),
    pytest.param("--- a/f\n+++ b/f\n", "cd {b} && cat {d} | git apply", "f", id="c-git-apply-cat"),
    pytest.param("diff --git a/../../BKit/app/f b/x\nsimilarity index 100%\nrename from ../../BKit/app/f\nrename to x\n", "git apply {d}", "f", id="c-git-rename-from"),
    pytest.param("diff --git a/x b/../../BKit/app/g\nsimilarity index 100%\nrename from x\nrename to ../../BKit/app/g\n", "git apply {d}", "g", id="c-git-rename-to"),
    pytest.param("diff --git a/x b/g\nsimilarity index 100%\nrename from x\nrename to g\n", "git apply --directory=../../BKit/app {d}", "g", id="c-git-rename-directory"),
    pytest.param('--- "a/../../BKit/app/x\\ty"\n+++ "a/../../BKit/app/x\\ty"\n', "git apply {d}", "x\ty", id="c-git-quoted"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'bash -c "cat /dev/null | cat; patch -p0" < {d}', "f", id="d-bash-c-semicolon"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'sh -c "cat /dev/null | cat && patch -p0" < {d}', "f", id="d-sh-c-and"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'eval "cat /dev/null | cat || patch -p0" < {d}', "f", id="d-eval-or"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'env -S "cat /dev/null | cat & patch -p0" < {d}', "f", id="d-env-S-background"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | {{ true; patch -p0; }}", "f", id="d-pipe-brace-group"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} | ( echo ")"; patch -p0 )', "f", id="d-pipe-subshell-quoted-paren"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | while read l; do patch -p0; done", "f", id="d-pipe-while"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'bash -c \'cat /dev/null "|" && patch -p0\' < {d}', "f", id="d-literal-pipe-and"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'bash -c \'cat /dev/null "|" ; patch -p0\' < {d}', "f", id="d-literal-pipe-semicolon"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | echo $(true; patch -p0)", "f", id="d-pipe-dollar-substitution"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | echo `true; patch -p0`", "f", id="d-pipe-backtick-substitution"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | echo <(true; patch -p0)", "f", id="d-pipe-process-substitution"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | (<(true; patch -p0))", "f", id="d-pipe-glued-process-substitution"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} |<(true; patch -p0)", "message:patch -i", id="d-pipe-glued-pipe-process-substitution"),
])
def test_diff_lines(guard, diff, command, refused):
    decide, a, b = guard
    d = Path(os.environ["HOME"]) / "input.diff"
    di = Path(os.environ["HOME"]) / "inside.diff"
    hunk = "@@ -1 +1 @@\n-old\n+new\n"
    d.write_text(diff + ("" if diff.startswith("diff --git") else hunk))
    di.write_text("--- f\n+++ f\n" + hunk)
    p1, p2 = Path(os.environ["HOME"]) / "part1.diff", Path(os.environ["HOME"]) / "part2.diff"
    p1.write_text("--- ../")
    p2.write_text("../BKit/app/f\n+++ ../BKit/app/f\n" + hunk)
    (a / "sub").mkdir()
    (a / "sub/dd").write_text(diff + hunk)
    paths = {"a": a, "b": b, "af": a / "f", "d": d, "di": di, "p1": p1, "p2": p2}
    result = decide("Bash", {"command": command.format(
        **{key: shlex.quote(str(path)) for key, path in paths.items()}
    )}, str(a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        assert (refused[8:] if refused.startswith("message:") else str(b / refused)) in result
