# codechi:test rit
import os
from pathlib import Path
import shlex

import pytest


LINE = 'cd /x; cd /y; cd /z; echo "$(echo hi)"'


@pytest.mark.parametrize("command", [
    LINE.replace("echo hi", LINE),
    LINE + "; eval " + shlex.quote(LINE),
], ids=["nested-folders", "eval-chain"])
def test_substitution_budget(guard, monkeypatch, command):
    """A single line fits. Nesting or evaluating another copy spends the same budget."""
    from dan.hooks.zone_guard import judge_substitutions

    assert judge_substitutions._BUDGET == 1024
    monkeypatch.setattr(judge_substitutions, "_BUDGET", 5)
    assert guard.decide("Bash", {"command": LINE}, str(guard.a)) is None
    result = guard.decide("Bash", {"command": command}, str(guard.a))
    assert result and "cannot judge this many command substitutions (5," in result


def test_glob_bodies_spend_substitution_budget(guard, monkeypatch):
    from dan.hooks.zone_guard import judge_substitutions

    monkeypatch.setattr(judge_substitutions, "_BUDGET", 5)
    line = "echo " + " ".join("a(e:'ls':)" for _ in range(6))
    assert guard.decide("Bash", {"command": "echo a(e:'ls':) a(e:'ls':)"}, str(guard.a)) is None
    result = guard.decide("Bash", {"command": line}, str(guard.a))
    assert result and "(5," in result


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
    pytest.param('echo "$(cat <<\'EOF\'\nfix the `)` thing, don\'t $(rm {bf})\nEOF\n)"', "message:could not read", id="u1-quoted-heredoc-literal"),
    pytest.param("cat <<EOF\n$(rm {bf})\nEOF", "f", id="u1-unquoted-heredoc-body"),
    pytest.param("cat <<'A'\nx\nA\ncat <<B\nit's $(rm {bf})\nB", "f", id="u1-second-heredoc-body"),
    pytest.param("cat <<A; cat <<B\nx\nA\nit's $(rm {bf})\nB", "f", id="u1-two-heredocs-one-line"),
    pytest.param("cat <<E <<F\necho 'a\nE\nF\ntouch {bf}\necho 'b\n", "message:could not read this command line", id="heredoc-doubt-body-quote"),
    pytest.param('x=\'$(touch {bf})\'; echo "${{x@P}}"', "message:expands a prompt string", id="prompt-expansion-double-quoted"),
    pytest.param("x='$(touch {bf})'\ncat <<E\n${{x@P}}\nE", "message:expands a prompt string", id="prompt-expansion-heredoc-body"),
    pytest.param("echo ${{x@P}} > {bf}", "message:expands a prompt string", id="prompt-expansion-unquoted"),
    pytest.param("echo ${{x@\\\nP}}", "message:expands a prompt string", id="prompt-expansion-joined"),
    pytest.param('echo "$(echo ${{x@P}})"', "message:expands a prompt string", id="prompt-expansion-in-substitution"),
    pytest.param("echo '${{x@P}}'", "message:expands a prompt string", id="prompt-expansion-single-quoted"),
    pytest.param("a[0]='$(touch {bf})'; i=0; echo \"${{a[${{i}}]@P}}\"", "message:expands a prompt string", id="prompt-expansion-nested-subscript"),
    pytest.param("echo \"${{a[\"}}\"]@P}}\" > /dev/null", "message:expands a prompt string", id="prompt-expansion-quoted-brace-subscript"),
    pytest.param('echo "${{x@Q}}" > /dev/null', None, id="prompt-expansion-quote-transform-allowed"),
    pytest.param('p=P; bash -c "echo \\${{x@$p}}"', "message:expands a prompt string", id="prompt-expansion-built-bash-c"),
    pytest.param('p=P; eval "echo \\${{x@$p}}"', "message:expands a prompt string", id="prompt-expansion-built-eval"),
    pytest.param("eval 'echo ${{x@`echo P`}}'", "message:expands a prompt string", id="prompt-expansion-built-backtick"),
    pytest.param("PS4='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-plain"),
    pytest.param("export PS4='$(touch {bf})'; bash -xc true", "message:PS4", id="ps4-export-bash-x"),
    pytest.param("PS4='$(touch {bf})' bash -xc true", "message:PS4", id="ps4-prefix"),
    pytest.param("declare -x PS4='`touch {bf}`'; set -x; true", "message:PS4", id="ps4-declare-backtick"),
    pytest.param("env PS4='$(touch {bf})' bash -xc true", "message:PS4", id="ps4-env"),
    pytest.param('bash -c "PS4=\'\\$(touch {bf})\'; set -x; true"', "message:PS4", id="ps4-inside-bash-c"),
    pytest.param("read PS4 < /dev/null; set -x; true", "message:PS4", id="ps4-read-target"),
    pytest.param("X=PS4; read $X < /dev/null; set -x; true", "message:PS4", id="ps4-read-dynamic-target"),
    pytest.param("read P?? < /dev/null; set -x; true", "message:PS4", id="ps4-read-glob-target"),
    pytest.param("read PS* < /dev/null; set -x; true", "message:PS4", id="ps4-read-star-target"),
    pytest.param("read `echo PS4` < /dev/null; set -x; true", "message:PS4", id="ps4-read-backtick-target"),
    pytest.param("X=PS4; read -p $X y < /dev/null; set -x; true", "message:PS4", id="ps4-read-zsh-prompt-dynamic"),
    pytest.param("X=PS4; read $X?hi < /dev/null; set -x; true", "message:PS4", id="ps4-read-zsh-prompt-name-dynamic"),
    pytest.param("X=PS4; printf -v $X %s x; set -x; true", "message:PS4", id="ps4-printf-v-dynamic"),
    pytest.param("X=PS4; mapfile $X < /dev/null; set -x; true", "message:PS4", id="ps4-mapfile-dynamic"),
    pytest.param("X=PS4; readarray $X < /dev/null; set -x; true", "message:PS4", id="ps4-readarray-dynamic"),
    pytest.param("X=PS4; for $X in a; do :; done; set -x; true", "message:PS4", id="ps4-for-dynamic"),
    pytest.param("read 'arr[0]' x < /dev/null; set -x; true", "message:so the guard cannot tell which variable it sets", id="ps4-read-subscript-glob-refused"),
    pytest.param("read 'Name?hi' < /dev/null; set -x; true", "message:so the guard cannot tell which variable it sets", id="ps4-read-bash-prompt-literal-refused"),
    pytest.param("read -aPS4 < /dev/null; set -x; true", "message:PS4", id="ps4-read-attached-array"),
    pytest.param("read -raPS4 < /dev/null; set -x; true", "message:PS4", id="ps4-read-cluster-attached-array"),
    pytest.param("read -rp PS4 x < /dev/null; set -x; true", "message:PS4", id="ps4-read-cluster-prompt"),
    pytest.param("read -sp PS4 x < /dev/null; set -x; true", "message:PS4", id="ps4-read-silent-prompt"),
    pytest.param("read -p PS4 x < /dev/null; set -x; true", "message:PS4", id="ps4-read-zsh-prompt"),
    pytest.param("read 'PS4?hi' < /dev/null; set -x; true", "message:PS4", id="ps4-read-zsh-prompt-name"),
    pytest.param("read -A PS4 < /dev/null; set -x; true", "message:PS4", id="ps4-read-zsh-array"),
    pytest.param("read -n 1 x < /dev/null; set -x; true", None, id="ps4-read-zsh-count-allowed"),
    pytest.param("read -t 5 x < /dev/null; set -x; true", None, id="ps4-read-zsh-timeout-allowed"),
    pytest.param("read -p 'Name: ' x < /dev/null; set -x; true", None, id="ps4-read-zsh-prompt-text-allowed"),
    pytest.param("read -paPS4 x < /dev/null; set -x; true", None, id="ps4-read-attached-prompt"),
    pytest.param("read -dPS4 x < /dev/null; set -x; true", None, id="ps4-read-attached-delimiter"),
    pytest.param("seq {{1..300}}", None, id="ps4-brace-limit-non-setter"),
    pytest.param("read x{{1..300}} < /dev/null", "message:could not expand the braces", id="ps4-brace-limit-read"),
    pytest.param("PS4='$(touch {bf})' seq {{1..300}}", "message:PS4", id="ps4-brace-limit-prefix"),
    pytest.param("printf -v PS4 %s x; set -x; true", "message:PS4", id="ps4-printf-v-target"),
    pytest.param("for PS4 in a; do set -x; true; done", "message:PS4", id="ps4-for-target"),
    pytest.param("PS4[0]='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-subscript"),
    pytest.param("declare PS4[0]='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-declare-subscript"),
    pytest.param("read 'PS4[0]' < /dev/null; set -x; true", "message:PS4", id="ps4-read-subscript-target"),
    pytest.param("declare PS4[x=0]='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-declare-subscript-equals"),
    pytest.param("let 'PS4[x=0]=1'; set -x; true", "message:PS4", id="ps4-let-subscript-equals-target"),
    pytest.param("declare -n r=PS4; r='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-nameref"),
    pytest.param("declare -n r; r=PS4; r='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-nameref-late-target"),
    pytest.param("declare -n PS4=X; X='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-nameref-named-ps4"),
    pytest.param("declare {{-n,}} r=PS4; r='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-brace-nameref-flag"),
    pytest.param("declare -n r={{x,PS4}}; r='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-brace-nameref-target"),
    pytest.param("declare {{PS4,x}}='$(touch {bf})'; set -x; true", "message:PS4", id="ps4-brace-declare-name"),
    pytest.param("export {{PS4,x}}='$(touch {bf})'; bash -xc true", "message:PS4", id="ps4-brace-export-name"),
    pytest.param("read {{PS4,x}} < /dev/null; set -x; true", "message:PS4", id="ps4-brace-read-target"),
    pytest.param("read -d {{,PS4}} < /dev/null; set -x; true", "message:PS4", id="ps4-zsh-empty-brace-read-delim"),
    pytest.param("read -u {{,PS4}} < /dev/null; set -x; true", "message:PS4", id="ps4-zsh-empty-brace-read-fd"),
    pytest.param("getopts {{,PS4}}; set -x; true", "message:PS4", id="ps4-zsh-empty-brace-getopts"),
    pytest.param("read -d {{,x}} < /dev/null; true", None, id="ps4-zsh-empty-brace-control"),
    pytest.param("PS4=; : ${{PS4:='$(touch {bf})'}}; set -x; true", "message:PS4", id="ps4-default-assign"),
    pytest.param("PS4='+ x '; set -x; true", None, id="ps4-literal-allowed"),
    pytest.param("cat <<EOF\nit's $(rm {bf})", "message:command substitution", id="u1-unterminated-heredoc"),
    pytest.param("echo " + "$(echo " * 600 + "true" + ")" * 600, "message:command substitution", id="u1-deep-nesting"),
    pytest.param("echo " + "$(" * 600 + "true" + ")" * 600, "message:is rewritten by the shell", id="u1-deep-nesting-command-word"),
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
    pytest.param("echo x | git apply", "message:git apply or git am reading a pipe", id="c-git-apply-pipe"),
])
@pytest.mark.usefixtures("shallow_stack")
def test_shell_lines(guard, command, refused):
    decide, a, b = guard.decide, guard.a, guard.b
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
    pytest.param("--- Cargo.lock\n+++ Cargo.lock\n", "cd {b} && patch -r /dev/null -V t -z /../../../AKit/app/g Cargo.lock < {d}", "Cargo.lock.~1~", id="c-patch-numbered"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'echo "$(patch -p0 < {di})"', None, id="u1-double-quoted-patch-inside"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} | echo "$(patch -p0)"', "f", id="u1-pipe-into-double-quoted"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "f() {{ patch -p0; }}; cat {d} | f", "message:patch -i", id="u2-function-pipe"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "f() {{ patch -p0 < {di}; }}; cat {d} | f", None, id="u2-function-own-redirect-inside"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "function f {{ patch -p0; }}; f < {d}", "message:patch -i", id="u2-function-keyword-redirect"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "f() patch -p0; cat {d} | f", "message:patch -i", id="u2-function-bare-body"),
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
    pytest.param("--- a/f\n+++ b/f\n", 'git -C "$D" apply {d}', "message:run it from a literal folder", id="c-git-apply-unknown-folder"),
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
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | while read l; do patch -p0; done < {di}", "message:cannot read the diff", id="d-pipe-while-done-redirect"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | echo for; true; patch -p0; echo done", "message:cannot read the diff", id="d-pipe-keyword-words"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} | echo "for"; true; patch -p0; echo "done"', "message:cannot read the diff", id="d-pipe-quoted-keyword-words"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | {{ true; }}; patch -p0", "message:cannot read the diff", id="d-pipe-brace-then-patch"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | {{ true; }}; ( patch -p0 )", "message:cannot read the diff", id="d-pipe-brace-then-subshell-patch"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | ( true ); patch -p0", "message:cannot read the diff", id="d-pipe-subshell-then-patch"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} | ( echo ); patch -p0 ")"', "message:cannot read the diff", id="d-pipe-quoted-close-after"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} | "{{" true; patch -p0; "}}"', "message:cannot read the diff", id="d-pipe-quoted-brace-group"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} | echo $ "(" true; patch -p0; ")"', "message:cannot read the diff", id="d-pipe-quoted-dollar-paren"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} "|" {{ true; patch -p0; }}', "message:cannot read the diff", id="d-quoted-pipe-brace-group"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'cat {d} | "while" true; patch -p0; "done"', "message:cannot read the diff", id="d-pipe-quoted-while"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | {{ exec 0< {di}; patch -p0; }}", "message:cannot read the diff", id="d-pipe-group-exec-stdin"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {di} | {{ while read l; do patch -p0; done < {d}; }}", "message:cannot read the diff", id="d-pipe-group-inner-done-redirect"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {di} | ( while read l; do patch -p0; done < {d} )", "message:cannot read the diff", id="d-pipe-subshell-inner-done-redirect"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | {{ command patch -p0; }}", "f", id="d-pipe-group-command-patch"),
    pytest.param("--- f\n+++ f\n", "cat {d} | {{ true; patch -p0; }}", None, id="d-pipe-brace-group-inside"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'bash -c \'cat /dev/null "|" && patch -p0\' < {d}', "f", id="d-literal-pipe-and"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", 'bash -c \'cat /dev/null "|" ; patch -p0\' < {d}', "f", id="d-literal-pipe-semicolon"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | echo $(true; patch -p0)", "f", id="d-pipe-dollar-substitution"),
    pytest.param("--- f\n+++ f\n", "cat {d} | echo $(patch -p0) x $(true) < {d}", "message:cannot read the diff", id="d-pipe-two-dollar-holder-redirect"),
    pytest.param("--- f\n+++ f\n", "cat {d} | echo $(patch -p0) < {d}", "message:cannot read the diff", id="d-pipe-dollar-holder-redirect"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | echo `true; patch -p0`", "message:strip count", id="d-pipe-backtick-substitution"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | echo <(true; patch -p0)", "f", id="d-pipe-process-substitution"),
    pytest.param("--- f\n+++ f\n", "cat {d} | echo $(patch -p0)", None, id="d-pipe-dollar-inside"),
    pytest.param("--- f\n+++ f\n", "cat {d} | echo <(patch -p0)", None, id="d-pipe-process-inside"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | echo `patch -p0`", "f", id="d-pipe-backtick-outside"),
    pytest.param("--- f\n+++ f\n", "git log | echo $(patch -p0)", "message:cannot read the diff", id="d-pipe-dollar-unknown"),
    pytest.param("--- f\n+++ f\n", "git log | echo <(patch -p0)", "message:cannot read the diff", id="d-pipe-process-unknown"),
    pytest.param("--- f\n+++ f\n", "git log | cat <<EOF; cat {d} | echo\n$(patch -p0)\nEOF", "message:cannot read the diff", id="d-pipe-heredoc-dollar-unknown"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} | (<(true; patch -p0))", "f", id="d-pipe-glued-process-substitution"),
    pytest.param("--- ../../BKit/app/f\n+++ ../../BKit/app/f\n", "cat {d} |<(true; patch -p0)", "message:patch -i", id="d-pipe-glued-pipe-process-substitution"),
])
def test_diff_lines(guard, diff, command, refused):
    decide, a, b = guard.decide, guard.a, guard.b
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
