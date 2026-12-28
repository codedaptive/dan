# codechi:test zut
import pytest

from dan.hooks.zone_guard.mapfile_operand import mapfile_operand


@pytest.mark.parametrize("args,whole,expected", [
    pytest.param(["-n", "$N", "arr"], {"$N": True}, ["arr"], id="quoted-count"),
    pytest.param(["-n", "$N", "arr"], {}, ["arr", "$N"], id="unquoted-count"),
    pytest.param(["-n", "$X", "arr"], {"$X": False}, ["arr", "$X"], id="not-whole-count"),
    pytest.param(["-$X", "1", "PS4"], {}, ["-$X", "1", "PS4"], id="dynamic-option-word"),
    pytest.param(["-$X", "1", "PS4"], {"-$X": True}, ["-$X", "1", "PS4"], id="quoted-dynamic-option-word"),
    pytest.param(["-t$X", "arr"], {"-t$X": True}, ["-t$X", "arr"], id="quoted-dynamic-letter-after-flag"),
    pytest.param(["-n$CNT", "arr"], {"-n$CNT": True}, ["arr"], id="quoted-count-name-holding-c"),
    pytest.param(["-n$N", "1", "PS4"], {"-n$N": True}, ["1", "PS4"], id="quoted-attached-value-may-be-empty"),
    pytest.param(["-n$X", "arr"], {}, ["-n$X", "arr"], id="unquoted-attached-value"),
    pytest.param(["-n$X", "arr"], {"$X": True}, ["-n$X", "arr"], id="attached-value-not-vouched-by-value-text"),
    pytest.param(["-C", "$cb", "-$X", "1", "PS4"], {}, ["$cb", "-$X", "1", "PS4"], id="names-before-dynamic-option"),
    pytest.param(["-C$cb", "-c", "1", "arr"], {"-C$cb": True}, ["-C$cb", "-c", "1", "arr"], id="quoted-attached-callback"),
    pytest.param(["-u", "3", "arr"], {}, ["arr"], id="literal-fd"),
    pytest.param(["-C", "$cb", "-c", "1", "arr"], {"$cb": True}, ["arr", "$cb"], id="quoted-callback"),
    pytest.param(["-C", "echo hi", "-c", "1", "arr"], {}, ["arr", "echo hi"], id="literal-callback"),
    pytest.param(["-n", "1", "$X"], {}, ["$X"], id="dynamic-operand"),
    pytest.param(["-tn2", "PS4"], {}, ["PS4"], id="cluster-attached-count"),
    pytest.param(["-tn", "2", "x"], {}, ["x"], id="cluster-separate-count"),
    pytest.param(["-n5", "a", "b"], {}, ["a"], id="first-operand"),
    pytest.param(["-dx", "arr"], {}, ["arr"], id="attached-delimiter"),
    pytest.param(["-O", "1", "-s", "2", "arr"], {}, ["arr"], id="origin-and-skip"),
    pytest.param(["--", "-x"], {}, ["-x"], id="end-options"),
    pytest.param([], {}, ["MAPFILE"], id="default-empty"),
    pytest.param(["-t"], {}, ["MAPFILE"], id="default-option"),
    pytest.param(["-n"], {}, ["MAPFILE"], id="default-missing-value"),
])
def test_mapfile_operand(args, whole, expected):
    assert mapfile_operand(args, whole) == expected
