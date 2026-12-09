import pytest


@pytest.mark.parametrize("shared_history", ["old", "new"], indirect=True)
@pytest.mark.parametrize(
    "land,expected",
    [
        ("[land]\n", None),
        ('[land]\nhistory = "ccwuji"\n', None),
        ('[land]\nhistory = "jj"\n', "jj"),
        ('[land]\nhistory = "git"\n', "fake invalid history: git"),
    ],
    ids=["absent", "ccwuji", "jj", "git"],
)
def test_history_problem(runtime_codeteam, shared_history, tmp_path, land, expected):
    manifest = tmp_path / "team.toml"
    manifest.write_text(land)
    result = runtime_codeteam.history_problem(manifest)
    if expected == "jj":
        assert isinstance(result, str) and "jj" in result
    else:
        assert result == expected
