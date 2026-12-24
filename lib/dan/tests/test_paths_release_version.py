# codechi:test zut
import pytest

from dan.paths.release_version import release_version


@pytest.mark.parametrize("text, expected", [
    pytest.param('[build-system]\nrequires = []\n[project]\nname = "dan"\nversion = "1.1.0.dev0"\n', "1.1.0.dev0", id="version-present"),
])
def test_release_version(text, expected):
    assert release_version(text) == expected


@pytest.mark.parametrize("text", [
    pytest.param('[project]\nname = "dan"\n', id="key-missing"),
    pytest.param('[tool.x]\nversion = "1.1.0.dev0"\n', id="project-missing"),
    pytest.param('[project]\nversion = 5\n', id="version-not-string"),
    pytest.param('[project\nversion = "1.1.0.dev0"\n', id="not-toml"),
])
def test_release_version_refuses(text):
    with pytest.raises(ValueError):
        release_version(text)
