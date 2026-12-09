import sys

import pytest


@pytest.mark.parametrize(
    "land,expected",
    [
        ("[land]\n", None),
        ('[land]\nhistory = "ccwuji"\n', None),
        ('[land]\nhistory = "jj"\n',
         '[land] history = \'jj\' in {manifest}: codeteam knows only "ccwuji"'),
        ('[land]\nhistory = "git"\n',
         '[land] history = \'git\' in {manifest}: codeteam knows only "ccwuji"'),
        ('land = 1\n', '[land] = 1 in {manifest}: codeteam needs a table'),
    ],
    ids=["absent", "ccwuji", "jj", "git", "land-not-table"],
)
def test_history_problem(runtime_codeteam, tmp_path, monkeypatch, land, expected):
    manifest = tmp_path / "team.toml"
    manifest.write_text(land)
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.syspath_prepend(str(runtime_codeteam.TOOL_DIR / "share"))
    monkeypatch.delitem(sys.modules, "codeteam_jj", raising=False)
    assert runtime_codeteam.history_problem(manifest) == (
        expected.format(manifest=manifest) if expected is not None else None
    )
