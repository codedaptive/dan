# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.paths.landed_checkpoints import landed_checkpoints


VALID = '{"landed":"t1","zone":"alpha","ref":"ref-a","sha":"sha-a"}\n'


@pytest.mark.parametrize("log, expected", [
    pytest.param(None, [], id="missing-log"),
    pytest.param('not json\n[]\n{"landed":"t1","zone":"alpha","ref":42,"sha":"sha-a"}\n', [], id="all-invalid"),
    pytest.param(VALID + 'not json\n', [("ref-a", "sha-a")], id="bad-json"),
    pytest.param(VALID + '[]\n"string"\n42\n', [("ref-a", "sha-a")], id="non-object"),
    pytest.param(VALID + '{"zone":"alpha","ref":"bad","sha":"bad"}\n',
                 [("ref-a", "sha-a")], id="landed-missing"),
    pytest.param(VALID + '{"landed":null,"zone":"alpha","ref":"bad","sha":"bad"}\n',
                 [("ref-a", "sha-a")], id="landed-non-string"),
    pytest.param(VALID + '{"landed":"t2","ref":"bad","sha":"bad"}\n',
                 [("ref-a", "sha-a")], id="zone-missing"),
    pytest.param(VALID + '{"landed":"t2","zone":42,"ref":"bad","sha":"bad"}\n',
                 [("ref-a", "sha-a")], id="zone-non-string"),
    pytest.param(VALID + '{"landed":"t2","zone":"alpha","sha":"bad"}\n',
                 [("ref-a", "sha-a")], id="ref-missing"),
    pytest.param(VALID + '{"landed":"t2","zone":"alpha","ref":42,"sha":"bad"}\n',
                 [("ref-a", "sha-a")], id="ref-non-string"),
    pytest.param(VALID + '{"landed":"t2","zone":"alpha","ref":"bad"}\n',
                 [("ref-a", "sha-a")], id="sha-missing"),
    pytest.param(VALID + '{"landed":"t2","zone":"alpha","ref":"bad","sha":null}\n',
                 [("ref-a", "sha-a")], id="sha-non-string"),
    pytest.param(
        VALID
        + '{"landed":"t2","zone":"beta","ref":"ref-b","sha":"sha-b"}\n'
        + '{"landed":"t3","zone":"alpha","ref":"ref-new","sha":"sha-new"}\n'
        + '{"landed":"t4","zone":"gamma","ref":"ref-c","sha":"sha-c"}\n'
        + '{"landed":"t5","zone":"alpha","ref":"invalid","sha":null}\n',
        [("ref-new", "sha-new"), ("ref-b", "sha-b"), ("ref-c", "sha-c")],
        id="latest-per-zone",
    ),
])
def test_landed_checkpoints(log, expected):
    land = Path("/land")
    files = FakeFiles(land, clock=FakeClock())
    if log is not None:
        files.write_text(land / "landed.log", log)
    assert landed_checkpoints(files, land) == expected
