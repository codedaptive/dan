import pytest

from zone_guard_config_seats import check_config_write, config_seat
from zone_guard_scratch_fixtures import guard, scratch


@pytest.mark.parametrize("command,refused,token", [
    pytest.param("export PARALLEL=; eval 'read PARALLEL <<< x'; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-eval-read"),
    pytest.param("export PARALLEL=; eval 'printf -v PARALLEL %s x'; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-eval-printf"),
    pytest.param("export PARALLEL=; eval 'mapfile PARALLEL <<< x'; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-eval-mapfile"),
    pytest.param("export PARALLEL=; eval 'read PARALLEL' <<< x; eval 'parallel echo ::: a'", True, "with `PARALLEL` set", id="eval_setters-eval-read-eval-parallel"),
    pytest.param("export PARALLEL=; for PARALLEL in x; do :; done; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-for"),
    pytest.param("export PARALLEL=; select PARALLEL in x; do break; done; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-select"),
    pytest.param("export PARALLEL=; (( PARALLEL = 5 )); parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-arithmetic-assign"),
    pytest.param("export PARALLEL=; (( PARALLEL++ )); parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-arithmetic-increment"),
    pytest.param("export PARALLEL=; : $(( PARALLEL = 5 )); parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-arithmetic-expansion"),
    pytest.param("export PARALLEL=; : ${PARALLEL:=--profile=x}; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-parameter-colon-assign"),
    pytest.param("export PARALLEL=; : ${PARALLEL=--profile=x}; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-parameter-assign"),
    pytest.param("export PARALLEL=; eval 'for PARALLEL in x; do :; done'; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-eval-for"),
    pytest.param("PARALLEL_SHELL=/tmp/x parallel echo ::: a", True, "with `PARALLEL_SHELL` set", id="eval_setters-shell-inline"),
    pytest.param("export PARALLEL_SHELL=/tmp/x; parallel echo ::: a", True, "with `PARALLEL_SHELL` set", id="eval_setters-shell-export"),
    pytest.param("PARALLEL_SHELL= parallel echo ::: a", False, None, id="eval_setters-shell-empty"),
    pytest.param("for PARALLEL in x; do :; done; parallel echo ::: a", False, None, id="eval_setters-for-unexported"),
    pytest.param(": ${PARALLEL:=x}; parallel echo ::: a", False, None, id="eval_setters-parameter-unexported"),
    pytest.param("export PARALLEL=; wait -p PARALLEL; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-wait"),
    pytest.param("export PARALLEL=; read -a PARALLEL <<< x; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-read-array"),
    pytest.param("export PARALLEL=; read -rp PARALLEL x <<< y; parallel echo ::: a", True, "with `PARALLEL` set", id="read_zsh-prompt-target"),
    pytest.param("export PARALLEL=; X=PARALLEL; read -p $X y <<< z; parallel echo ::: a", True, "bash expands PS4 before each traced command", id="read_zsh-prompt-dynamic-target"),
    pytest.param("export PARALLEL=; read PARA* x <<< y; parallel echo ::: a", True, "so the guard cannot tell which variable it sets", id="read_zsh-glob-target"),
    pytest.param("export PARALLEL=; read -t 5 x <<< y; parallel echo ::: a", False, None, id="read_zsh-timeout-allowed"),
    pytest.param("export PARALLEL=; read -n 1 x <<< y; parallel echo ::: a", False, None, id="read_zsh-count-allowed"),
    pytest.param("export PARALLEL=; read -p 'Name: ' x <<< y; parallel echo ::: a", False, None, id="read_zsh-prompt-text-allowed"),
    pytest.param("export PARALLEL=; readonly PARALLEL=x; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-readonly"),
    pytest.param("export PARALLEL=; local PARALLEL=x; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-local"),
    pytest.param("set -a; PARALLEL=x; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-set-a"),
    pytest.param("set -o allexport; read PARALLEL; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-allexport-read"),
    pytest.param("f() { read PARALLEL <<< --jobs; }; export PARALLEL=; f; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-defined-before-export"),
    pytest.param("function f { read PARALLEL <<< --jobs; }; export PARALLEL=; f; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-keyword"),
    pytest.param("export PARALLEL=; f() { read $1 <<< --jobs; }; f PARALLEL; parallel echo ::: a", True, "bash expands PS4 before each traced command", id="setter_forms-fn-positional"),
    pytest.param("export PARALLEL=; n=PARALLEL; read $n <<< --jobs; parallel echo ::: a", True, "bash expands PS4 before each traced command", id="setter_forms-read-expanded"),
    pytest.param('export PARALLEL=; printf -v "$n" x; parallel echo ::: a', True, "bash expands PS4 before each traced command", id="setter_forms-printf-expanded-quoted"),
    pytest.param("export PARALLEL=; n=PARALLEL; printf -v $n %s --jobs; parallel echo ::: a", True, "bash expands PS4 before each traced command", id="setter_forms-printf-expanded"),
    pytest.param("export PARALLEL=; n=PARALLEL; mapfile $n < /dev/null; parallel echo ::: a", True, "bash expands PS4 before each traced command", id="setter_forms-mapfile-expanded"),
    pytest.param("export PARALLEL=; declare -n r=PARALLEL; r=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-declare-nameref"),
    pytest.param("export PARALLEL=; declare {-n,} r=PARALLEL; r=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-declare-brace-nameref"),
    pytest.param("export PARALLEL=; read -d {,PARALLEL} <<< --jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-zsh-empty-brace-read-delim"),
    pytest.param("export PARALLEL=; read -d {,x} <<< --jobs; parallel echo ::: a", False, None, id="setter_forms-zsh-empty-brace-control"),
    pytest.param("export PARALLEL=; typeset -n r=PARALLEL; r=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-typeset-nameref"),
    pytest.param("export PARALLEL=; local -n r=PARALLEL 2>/dev/null; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-local-nameref"),
    pytest.param("declare -n r=PARALLEL; export PARALLEL=; r=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-nameref-then-export"),
    pytest.param('export PARALLEL=; let "PARALLEL = 1"; parallel echo ::: a', True, "with `PARALLEL` set", id="setter_forms-let-spaced"),
    pytest.param("export PARALLEL=; let PARALLEL+=1; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-let-append"),
    pytest.param("export PARALLEL+=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-export-append-alone"),
    pytest.param("export PARALLEL=; export PARALLEL+=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-export-append"),
    pytest.param("export PARALLEL=; declare PARALLEL+=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-declare-append"),
    pytest.param("export PARALLEL=; declare -x PARALLEL+=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-declare-x-append"),
    pytest.param("declare {-x,} PARALLEL=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-declare-brace-export"),
    pytest.param("typeset {-x,} PARALLEL=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-typeset-brace-export"),
    pytest.param("export PARALLEL=; builtin export PARALLEL+=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-builtin-export-append"),
    pytest.param("export PARALLEL=; PARALLEL[0]=--jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-array-element"),
    pytest.param("export PARALLEL=; echo ${PARALLEL[0]:=--jobs}; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-array-parameter"),
    pytest.param("export PARALLEL=; f() { echo hi; }; f; parallel echo ::: a", False, None, id="setter_forms-fn-no-setter"),
    pytest.param("f() { read PARALLEL <<< --jobs; }; export PARALLEL=; parallel echo ::: a", False, None, id="setter_forms-fn-not-called"),
    pytest.param("PARALLEL[0]=x; parallel echo ::: a", False, None, id="setter_forms-array-unexported"),
    pytest.param("export PARALLEL=; x=$(printf -v PARALLEL %s --jobs); parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-substitution-printf"),
    pytest.param("function f() { read PARALLEL <<< --jobs; }; export PARALLEL=; f; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-function-parens"),
    pytest.param("h() { f; }; f() { read PARALLEL <<< --jobs; }; export PARALLEL=; h; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-forward-caller"),
    pytest.param("f() if true; then read PARALLEL <<< --jobs; fi; export PARALLEL=; f; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-compound-body"),
    pytest.param("f() read PARALLEL <<< --jobs; export PARALLEL=; f; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-braceless-body"),
    pytest.param("f() { eval 'read PARALLEL <<< x'; }; export PARALLEL=; f; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-eval-body"),
    pytest.param("export PARALLEL=; coproc PARALLEL cat; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-coproc"),
    pytest.param("export PARALLEL=; coproc PARALLEL { cat; }; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-coproc-braces"),
    pytest.param("export PARALLEL=; coproc PARALLEL ( cat ); parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-coproc-parens"),
    pytest.param("eval 'f() { read PARALLEL <<< --jobs; }'; export PARALLEL=; f; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-defined-in-eval"),
    pytest.param("eval 'f() { read PARALLEL <<< --jobs; }'; export PARALLEL=; eval f; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-defined-in-eval-called-in-eval"),
    pytest.param("eval 'eval \"g() { read PARALLEL <<< --jobs; }\"'; export PARALLEL=; g; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms-fn-defined-in-nested-eval"),
    pytest.param("export PARALLEL=; coproc cat; parallel echo ::: a", False, None, id="setter_forms-coproc-unnamed"),
    pytest.param("export PARALLEL=; PARALLEL=--jobs :; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-special-colon-prefix"),
    pytest.param("export PARALLEL=; PARALLEL=--jobs export X=1; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-special-export-prefix"),
    pytest.param("export PARALLEL=; PARALLEL=--jobs trap - INT; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-special-trap-prefix"),
    pytest.param("export PARALLEL=; PARALLEL=--jobs unset X; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-special-unset-prefix"),
    pytest.param("export PARALLEL=; PARALLEL=--jobs . /dev/null; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-special-dot-prefix"),
    pytest.param("export PARALLEL=; : <<EOF\n${PARALLEL:=--jobs}\nEOF\nparallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-heredoc-colon-parameter"),
    pytest.param("export PARALLEL=; read X <<EOF\n${PARALLEL:=--jobs}\nEOF\nparallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-heredoc-read-parameter"),
    pytest.param("export PARALLEL=; set -A PARALLEL --jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-zsh-set-A"),
    pytest.param("export PARALLEL=; set +A PARALLEL --jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-zsh-set-plus-A"),
    pytest.param("export PARALLEL=; zparseopts -- j:=PARALLEL; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-zparseopts-array-spec"),
    pytest.param("export PARALLEL=; zparseopts -D -- j:=PARALLEL; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-zparseopts-D-array-spec"),
    pytest.param("export PARALLEL=; zparseopts -a PARALLEL j:; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-zparseopts-a"),
    pytest.param("export PARALLEL=x; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_more-export-plain-value"),
    pytest.param("export PARALLEL=; PARALLEL=--jobs cat; parallel echo ::: a", False, None, id="setter_forms_more-external-command-prefix"),
    pytest.param("export PARALLEL=; : <<'EOF'\n${PARALLEL:=--jobs}\nEOF\nparallel echo ::: a", False, None, id="setter_forms_more-heredoc-quoted"),
    pytest.param("export PARALLEL=; zparseopts -- j:=X; parallel echo ::: a", False, None, id="setter_forms_more-zparseopts-other-name"),
    pytest.param("export PARALLEL=; PARALLEL=--jobs :; export PARALLEL; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_holes-special-prefix-then-export"),
    pytest.param('export PARALLEL=; echo "<<A"\ncat <<EOF\nA\n${PARALLEL:=--jobs}\nEOF\nparallel echo ::: a', True, "with `PARALLEL` set", id="setter_forms_holes-heredoc-quoted-decoy-prior-line"),
    pytest.param('export PARALLEL=; echo "<<X"; cat <<EOF\n${PARALLEL:=--jobs}\nEOF\nparallel echo ::: a', True, "with `PARALLEL` set", id="setter_forms_holes-heredoc-decoy-same-line-separate"),
    pytest.param('export PARALLEL=; echo "<<X" <<EOF\n${PARALLEL:=--jobs}\nEOF\nparallel echo ::: a', True, "with `PARALLEL` set", id="setter_forms_holes-heredoc-decoy-same-line-joined"),
    pytest.param("export PARALLEL=; cat <<EOF\n$((PARALLEL=5))\nEOF\nparallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_holes-heredoc-arithmetic"),
    pytest.param("export PARALLEL=; cat <<EOF\n$[PARALLEL=5]\nEOF\nparallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_holes-heredoc-bracket-arithmetic"),
    pytest.param("export PARALLEL=; cat <<'EOF'\n$((PARALLEL=5))\nEOF\nparallel echo ::: a", False, None, id="setter_forms_holes-heredoc-quoted-arithmetic"),
    pytest.param("export PARALLEL=; set -o pipefail -A PARALLEL --jobs; parallel echo ::: a", True, "with `PARALLEL` set", id="setter_forms_holes-set-option-array"),
])
def test_parallel_setters(guard, command, refused, token):
    guard(command, refused, token)


@pytest.mark.parametrize("session,command,refused", [
    pytest.param({"PARALLEL": ""}, "n=PARALLEL; read $n <<< --jobs; parallel echo ::: a", ("bash expands PS4 before each traced command",), id="setter_forms_more-session-read-expanded"),
    pytest.param({"PARALLEL": ""}, "n=PARALLEL; printf -v $n %s --jobs; parallel echo ::: a", ("bash expands PS4 before each traced command",), id="setter_forms_more-session-printf-expanded"),
    pytest.param({"PARALLEL": ""}, 'PARALLEL=x eval "PARALLEL=--jobs"; parallel echo ::: a', ("with `PARALLEL` set",), id="setter_forms_more-session-eval-shadow"),
    pytest.param({"PARALLEL": ""}, "PARALLEL=--jobs :; parallel echo ::: a", ("with `PARALLEL` set",), id="setter_forms_more-session-colon-prefix"),
    pytest.param({}, "n=PARALLEL; read $n <<< --jobs; parallel echo ::: a", ("bash expands PS4 before each traced command",), id="setter_forms_more-no-session-read-expanded"),
    pytest.param({"PARALLEL": ""}, "parallel echo ::: a", False, id="setter_forms_more-session-empty-plain"),
    pytest.param({"PARALLEL": ""}, "PARALLEL=--jobs; parallel echo ::: a", ("with `PARALLEL` set",), id="setter_forms_holes-session-bare-assignment"),
    pytest.param({}, "PARALLEL=--jobs; parallel echo ::: a", False, id="setter_forms_holes-no-session-bare-assignment"),
    pytest.param({"GIT_DIR": ""}, "GIT_DIR=/tmp/a :; git frob", ("`GIT_DIR`",), id="setter_forms_holes-session-git-dir-special-prefix"),
    pytest.param({}, "export GIT_DIR=; GIT_DIR=/tmp/a :; export GIT_DIR; git frob", ("`GIT_DIR`",), id="setter_forms_holes-git-dir-special-prefix-then-export"),
])
def test_parallel_setters_session(tmp_path, session, command, refused):
    setup = config_seat(tmp_path, "zoned")
    setup[0].env.update(session)
    check_config_write(setup, command, refused)


@pytest.mark.parametrize("command,refused", [
    pytest.param("f() { read PARALLEL <<< --jobs; }; x=f; export PARALLEL=; $x; parallel echo ::: a", ("is rewritten by the shell",), id="setter_forms-fn-variable-command"),
    pytest.param("f() { read PARALLEL <<< --jobs; }; export PARALLEL=; ${x:-f}; parallel echo ::: a", ("is rewritten by the shell",), id="setter_forms-fn-default-command"),
    pytest.param("f() { read PARALLEL <<< --jobs; }; export PARALLEL=; x=$(printf '\\146'); $x; parallel echo ::: a", ("is rewritten by the shell",), id="setter_forms-fn-substitution-command"),
])
def test_parallel_setters_no_lane(tmp_path, command, refused):
    check_config_write(config_seat(tmp_path, "orc"), command, refused)


@pytest.mark.parametrize("command,token", [
    pytest.param("export PARALLEL=; eval 'read PARALLEL <<< x'; parallel echo ::: a", "with `PARALLEL` set", id="eval_setters-packages-eval-read"),
    pytest.param("export PARALLEL=; eval 'printf -v PARALLEL %s x'; parallel echo ::: a", "with `PARALLEL` set", id="eval_setters-packages-eval-printf"),
    pytest.param("export PARALLEL=; eval 'mapfile PARALLEL <<< x'; parallel echo ::: a", "with `PARALLEL` set", id="eval_setters-packages-eval-mapfile"),
    pytest.param("export PARALLEL=; : ${PARALLEL:=--profile=x}; parallel echo ::: a", "with `PARALLEL` set", id="eval_setters-packages-parameter-colon-assign"),
    pytest.param("PARALLEL_SHELL=/tmp/x parallel echo ::: a", "with `PARALLEL_SHELL` set", id="eval_setters-packages-shell-inline"),
    pytest.param("export PARALLEL_SHELL=/tmp/x; parallel echo ::: a", "with `PARALLEL_SHELL` set", id="eval_setters-packages-shell-export"),
])
def test_parallel_setters_packages_only(guard, command, token):
    guard(command, True, token, packages_only=True)
