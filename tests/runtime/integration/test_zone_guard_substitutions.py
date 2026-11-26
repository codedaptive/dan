import functools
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
    pytest.param('codeteam2 say M general X NOTE Y "unclosed text', "message:could not read this command line", id="quoted-parens-unclosed-quote"),
    pytest.param("echo `cp {af} {bf}`", "f", id="u1-backtick-word"),
    pytest.param("echo `cp {af} {ag}`", None, id="u1-backtick-word-inside"),
    pytest.param("x=`rm {bf}`", "f", id="u1-backtick-assign"),
    pytest.param('echo "`rm {bf}`"', "f", id="u1-backtick-double-quoted"),
    pytest.param('x="$(rm {bf})"', "f", id="u1-dollar-double-quoted-assign"),
    pytest.param('echo "$(cp {af} {ag})"', None, id="u1-dollar-double-quoted-inside"),
    pytest.param("echo `echo \\`rm {bf}\\``", "f", id="u1-nested-escaped-backtick"),
    pytest.param('echo "$(echo `rm {bf}`)"', "f", id="u1-nested-double-quoted"),
    pytest.param("echo `rm {bf}", "message:command substitution", id="u1-unclosed-backtick"),
    pytest.param('echo "$(rm {bf}"', "message:command substitution", id="u1-unclosed-dollar-double-quoted"),
    pytest.param("echo '`rm {bf}`' '$(rm {bf})'", None, id="u1-single-quoted-literal"),
    pytest.param("echo hi # use `x", None, id="u1-comment-stray-backtick"),
    pytest.param('echo "$(cat <<\'EOF\'\nfix the `)` thing, don\'t $(rm {bf})\nEOF\n)"', None, id="u1-quoted-heredoc-literal"),
    pytest.param("cat <<EOF\n$(rm {bf})\nEOF", "f", id="u1-unquoted-heredoc-body"),
    pytest.param("cat <<'A'\nx\nA\ncat <<B\nit's $(rm {bf})\nB", "f", id="u1-second-heredoc-body"),
    pytest.param("cat <<A; cat <<B\nx\nA\nit's $(rm {bf})\nB", "f", id="u1-two-heredocs-one-line"),
    pytest.param("cat <<EOF\nit's $(rm {bf})", "message:command substitution", id="u1-unterminated-heredoc"),
    pytest.param("echo " + "$(echo " * 3000 + "true" + ")" * 3000, "message:command substitution", id="u1-deep-nesting"),
    pytest.param("echo " + "$(" * 3000 + "true" + ")" * 3000, "message:is rewritten by the shell", id="u1-deep-nesting-command-word"),
    pytest.param('cd {b} && echo "$(touch g)"', "g", id="u1-follows-cd"),
    pytest.param('echo "$(( $(rm {bf}) ))"', "f", id="u1-arithmetic-nested"),
    pytest.param("echo $(echo $'a\\'b'; rm {bf})", "message:command substitution", id="r-inner-unreadable"),
    pytest.param('echo "$\\\n(rm {bf})"', "f", id="r-dq-line-continuation"),
    pytest.param('echo "$(#)\nrm {bf})"', "f", id="r-comment-after-paren"),
    pytest.param("cat <<EOF\n  EOF\necho # $(rm {bf})\nEOF", "f", id="r-heredoc-blank-terminator"),
    pytest.param("cat <<$X\nit's $(rm {bf})\n$X", "message:command substitution", id="r-heredoc-dollar-delimiter"),
    pytest.param("echo ${{x:- # `rm {bf}`}}", "f", id="r-brace-hash"),
    pytest.param('echo "$(echo ${{x:-)}}; rm {bf})"', "f", id="r-brace-paren-in-dollar"),
    pytest.param('echo "${{x:-"\'"}}$(rm {bf})"', "f", id="r-brace-nested-quote"),
    pytest.param('echo ${{x:-"de fault"}} "${{x:-\'none\'}}"', None, id="r-brace-quoted-default"),
    pytest.param('echo "${{x:-"}}"}}$(rm {bf})"', "f", id="r-brace-quoted-closer"),
    pytest.param('echo "${{x:-\'}}\'}}$(rm {bf})"', "message:command substitution", id="r-brace-single-quoted-closer"),
    pytest.param('echo "$((echo a); rm {bf})"', "f", id="r-arith-fallback"),
    pytest.param("n=$(grep -c case {af})", None, id="r-case-argument"),
    pytest.param("(( x = 1 << n )); echo $x", None, id="r-top-arithmetic-shift"),
    pytest.param("echo $'a\\'b' > {bf}", "message:could not read this command line", id="fc2-unreadable-redirect"),
    pytest.param("rm {bf} $'a\\'b'", "message:could not read this command line", id="fc2-unreadable-write-tool"),
    pytest.param("echo $'it\\'s'", "message:could not read this command line", id="fc2-unreadable-echo"),
    pytest.param("r\\\nm {bf}", "f", id="fc2-joined-command"),
    pytest.param("echo 'x\\\ny' > {ag}", None, id="fc2-single-quoted-continuation"),
    pytest.param('cd {a}/x; cd {a}/y; cd {a}/z; echo "$(' * 10 + "echo hi" + ')"' * 10,
                 "message:cannot judge this many command substitutions", id="fc2-substitution-budget"),
    pytest.param(functools.reduce(lambda inner, _: 'cd {a}/x; cd {a}/y; cd {a}/z; echo "$(' * 4 + "echo hi" + ')"' * 4
                                  + "; eval " + shlex.quote(inner), range(9),
                                  'cd {a}/x; cd {a}/y; cd {a}/z; echo "$(' * 4 + "echo hi" + ')"' * 4),
                 "message:cannot judge this many command substitutions", id="fc2-substitution-budget-eval-chain"),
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
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'echo "$(patch -p0 < {d})"', "f", id="u1-double-quoted-patch"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'echo "$(patch -p0 < {di})"', None, id="u1-double-quoted-patch-inside"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} | echo "$(patch -p0)"', "f", id="u1-pipe-into-double-quoted"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "f() {{ patch -p0; }}; cat {d} | f", "message:patch -i", id="u2-function-pipe"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "f() {{ patch -p0 < {di}; }}; cat {d} | f", None, id="u2-function-own-redirect-inside"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "function f {{ patch -p0; }}; f < {d}", "message:patch -i", id="u2-function-keyword-redirect"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "f() patch -p0; cat {d} | f", "message:patch -i", id="u2-function-bare-body"),
])
def test_diff_lines(guard, diff, command, refused):
    decide, a, b = guard
    d = Path(os.environ["HOME"]) / "input.diff"
    di = Path(os.environ["HOME"]) / "inside.diff"
    hunk = "@@ -1 +1 @@\n-old\n+new\n"
    d.write_text(diff + hunk)
    di.write_text("--- f\n+++ f\n" + hunk)
    paths = {"a": a, "b": b, "af": a / "f", "ag": a / "g", "bf": b / "f", "d": d, "di": di}
    result = decide("Bash", {"command": command.format(
        **{key: shlex.quote(str(path)) for key, path in paths.items()}
    )}, str(a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        assert (refused[8:] if refused.startswith("message:") else str(b / refused)) in result
