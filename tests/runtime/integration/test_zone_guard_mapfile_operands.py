# codechi:test rit
import pytest


@pytest.mark.parametrize("command,refused", [
    pytest.param('mapfile -n "$N" arr < /dev/null; set -x; true', None, id="ps4-mapfile-count-value-allowed"),
    pytest.param('mapfile -u "$fd" arr < /dev/null; set -x; true', None, id="ps4-mapfile-fd-value-allowed"),
    pytest.param('readarray -n "$N" arr < /dev/null; set -x; true', None, id="ps4-readarray-count-value-allowed"),
    pytest.param('mapfile -C "$cb" -c 1 arr < /dev/null; set -x; true', "bash expands PS4 before each traced command", id="ps4-mapfile-callback-dynamic"),
    pytest.param("X='1 PS4'; mapfile -n $X arr < /dev/null; set -x; true", "bash expands PS4 before each traced command", id="ps4-mapfile-unquoted-value-dynamic"),
    pytest.param("X=PS4; mapfile -n 1 $X < /dev/null; set -x; true", "bash expands PS4 before each traced command", id="ps4-mapfile-operand-after-count-dynamic"),
    pytest.param("mapfile -n 1 PS4 < /dev/null; set -x; true", "bash expands PS4 before each traced command", id="ps4-mapfile-operand-after-count"),
    pytest.param("X=n; mapfile -$X 1 PS4 < /dev/null; set -x; true", "bash expands PS4 before each traced command", id="ps4-mapfile-dynamic-option-word"),
    pytest.param('X=n; mapfile "-$X" 1 PS4 < /dev/null; set -x; true', "bash expands PS4 before each traced command", id="ps4-mapfile-quoted-dynamic-option-word"),
    pytest.param('mapfile -n"$N" 1 PS4 < /dev/null; set -x; true', "bash expands PS4 before each traced command", id="ps4-mapfile-quoted-attached-value-may-be-empty"),
    pytest.param("X='Cprintf -v PS4 x'; mapfile \"-$X\" arr < /dev/null; set -x; true", "bash expands PS4 before each traced command", id="ps4-mapfile-quoted-option-word-callback"),
    pytest.param("X='1 PS4'; echo \"$X\" > /dev/null; mapfile -n$X arr < /dev/null; set -x; true", "bash expands PS4 before each traced command", id="ps4-mapfile-attached-value-vouched-elsewhere"),
    pytest.param("X='1 PS4'; echo \"$X\" > /dev/null; mapfile -n {$X,1} arr < /dev/null; set -x; true", "bash expands PS4 before each traced command", id="ps4-mapfile-brace-value-vouched-elsewhere"),
    pytest.param('mapfile -n"$N" arr < /dev/null; set -x; true', None, id="ps4-mapfile-quoted-attached-value-allowed"),
])
@pytest.mark.usefixtures("shallow_stack")
def test_mapfile_operands(guard, command, refused):
    result = guard.decide("Bash", {"command": command}, str(guard.a))
    if refused is None:
        assert result is None
    else:
        assert result is not None
        assert refused in result
