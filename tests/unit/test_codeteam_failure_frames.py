import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_failure_frames import failure_frames


@pytest.mark.parametrize("files,text,external,expected", [
    pytest.param(["src/a.py"], 'File "src/a.py", line 12, in f', False, [["src/a.py", 12]], id="python-file"),
    pytest.param(["src/a.py"], 'src/a.py:12: AssertionError', False, [["src/a.py", 12]], id="pytest"),
    pytest.param(["src/a.py"], '  --> src/a.py:12:5', False, [["src/a.py", 12]], id="rust-arrow"),
    pytest.param(["src/a.py"], 'panicked at src/a.py:12:5:', False, [["src/a.py", 12]], id="rust-panic"),
    pytest.param(["A.swift"], '{root}/A.swift:7:3: error: failure', False, [["A.swift", 7]], id="absolute"),
    pytest.param([], '{external}:2: error\nmissing.py:3: error', True, [], id="external-and-missing"),
    pytest.param(["a.py", "b.py"], 'b.py:4: error\na.py:3: error\nb.py:4:5: error\na.py:8: error',
                 False, [["b.py", 4], ["a.py", 3], ["a.py", 8]], id="deduplicated-order"),
])
def test_failure_frames(tmp_path, files, text, external, expected):
    for name in files:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
    external_path = tmp_path.parent / (tmp_path.name + "-outside.py")
    if external:
        external_path.write_text("")
    try:
        text = text.replace("{root}", str(tmp_path)).replace("{external}", str(external_path))
        assert failure_frames(text, tmp_path) == expected
    finally:
        if external:
            external_path.unlink()
