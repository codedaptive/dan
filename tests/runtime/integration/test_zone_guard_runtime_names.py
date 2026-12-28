# codechi:test zit
import pytest

_REFUSED = "so the guard cannot tell which variable it sets"
_NAMED = "`$n` is a variable name built when the line runs ($, a backtick or a glob), " + _REFUSED


@pytest.mark.parametrize("command,refused", [
    pytest.param("n=PS4; declare $n='x'", _NAMED, id="runtime-name-declare"),
    pytest.param("n=x; export $n=y", _REFUSED, id="runtime-name-export"),
    pytest.param("read a* < /dev/null", _REFUSED, id="runtime-name-glob-star"),
    pytest.param("n=x; coproc $n cat", _REFUSED, id="runtime-name-coproc"),
    pytest.param("n=x; (( $n = 1 ))", _REFUSED, id="runtime-name-arithmetic"),
    pytest.param("read arr[0] < /dev/null", _REFUSED, id="runtime-name-unquoted-subscript"),
    pytest.param("read ^PS4 < /dev/null", _REFUSED, id="runtime-name-zsh-caret-glob"),
    pytest.param("read PS4~x < /dev/null", _REFUSED, id="runtime-name-zsh-tilde-glob"),
    pytest.param("read +(PS4) < /dev/null", _REFUSED, id="runtime-name-extglob-plus"),
    pytest.param("let 'arr[0]=1'", _REFUSED, id="runtime-name-let-subscript"),
    pytest.param("export $RUNNER_INPUT", _REFUSED, id="runtime-name-typed-placeholder"),
    pytest.param("export $RUNNER_INPUT=1", _REFUSED, id="runtime-name-typed-placeholder-assigned"),
    pytest.param("sh -c 'export $RUNNER_INPUT'", _REFUSED, id="runtime-name-typed-placeholder-runner"),
    pytest.param("frob 'export $RUNNER_INPUT; true'", _REFUSED, id="runtime-name-typed-placeholder-refed-not-last"),
    pytest.param("frob 'sh -c \"export $RUNNER_INPUT\"'", _REFUSED, id="runtime-name-typed-placeholder-refed-nested"),
    pytest.param("frob 'export $RUNNER\"_\"INPUT'", _REFUSED, id="runtime-name-typed-placeholder-refed-quote-split"),
    pytest.param("frob 'export $RUNNER_INPU\"\"T'", _REFUSED, id="runtime-name-typed-placeholder-refed-empty-quote"),
    pytest.param("frob 'export $RUNNER_INPU\\T'", _REFUSED, id="runtime-name-typed-placeholder-refed-backslash"),
    pytest.param("frob 'export {\"\",$RUNNER_INPUT}'", _REFUSED, id="runtime-name-typed-placeholder-refed-quoted-brace"),
    pytest.param("frob 'export $RUNNER_INPUT #'", _REFUSED, id="runtime-name-typed-placeholder-refed-comment"),
    pytest.param("frob 'export X ; export \"$RUNNER_INPUT'", _REFUSED, id="runtime-name-typed-placeholder-refed-cut"),
    pytest.param("read -k 3 x < /dev/null", None, id="runtime-name-zsh-read-count-allowed"),
    pytest.param("export -f my-fn", None, id="runtime-name-function-name-allowed"),
    pytest.param("(( arr[0]=1 ))", None, id="runtime-name-arithmetic-subscript-allowed"),
    pytest.param("declare arr[0]=q", None, id="runtime-name-declare-subscript-allowed"),
    pytest.param("declare -n r=x; r=1", None, id="runtime-name-nameref-allowed"),
    pytest.param("read -r x < /dev/null", None, id="runtime-name-option-allowed"),
])
@pytest.mark.usefixtures("shallow_stack")
def test_runtime_names(guard, command, refused):
    result = guard.decide("Bash", {"command": command}, str(guard.a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        assert refused in result
