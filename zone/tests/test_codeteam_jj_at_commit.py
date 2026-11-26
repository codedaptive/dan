from types import SimpleNamespace

import pytest

from codeteam_jj_at_commit import jj_at_commit


@pytest.mark.parametrize("code, output, expected", [
    pytest.param(0, "abc123\nsrc/old.txt\nsrc/new.txt\nsrc/new.txt\n",
                 ("abc123", {"src/old.txt", "src/new.txt"}), id="id-and-paths"),
    pytest.param(0, "abc123\nsrc/with space.txt\nsrc/with\x0cform.txt\n",
                 ("abc123", {"src/with space.txt", "src/with\x0cform.txt"}), id="paths-with-space-and-form-feed"),
    pytest.param(0, "abc123\n", ("abc123", set()), id="clean-merge"),
    pytest.param(1, "", None, id="jj-fails"),
])
def test_jj_at_commit(tmp_path, code, output, expected):
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')

    def run(argv, **kwargs):
        return SimpleNamespace(returncode=code, stdout=output, stderr="failed" if code else "")

    assert jj_at_commit(tmp_path, {"JJ_CONFIG": str(config)}, run=run) == expected
