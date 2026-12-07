import pytest


# Read by conftest's manifest_history_check: (name, `[land] history` line, refused); None writes `land = "x"`.
MANIFEST_HISTORY_CASES = [
    ("absent", "", False),
    ("jj", 'history = "jj"\n', False),
    ("mr", 'history = "mr"\n', True),
    ("ccwuji", 'history = "ccwuji"\n', False),
    ("git", 'history = "git"\n', True),
    ("number", "history = 3\n", True),
    ("land-string", None, True),
]


@pytest.mark.parametrize(("name", "land", "bad"), MANIFEST_HISTORY_CASES,
                         ids=[case[0] for case in MANIFEST_HISTORY_CASES])
def test_refuse_manifest_history(name, land, bad, manifest_history_check):
    code, lines = manifest_history_check
    if bad:
        assert any(line.startswith(f"FAIL {name}.toml (history): JjError: ") for line in lines), lines
    else:
        assert not any(line.startswith(f"FAIL {name}.toml ") for line in lines), lines
    assert code == 1
