# codechi:test zut
import pytest
from dan.model.errors import JjError


@pytest.mark.parametrize("config_answer,expected", [
    pytest.param((0, "true\n"), ("a", "b"), id="sparse"),
    pytest.param((1, ""), (".",), id="unset"),
    pytest.param((0, "false\n"), (".",), id="false"),
    pytest.param((128, ""), None, id="config-error"),
])
def test_sparse_list_ccwuji(wire, ccwuji_case, config_answer, expected):
    folder, calls, answers, run = ccwuji_case
    answers[("config", "--get", "core.sparseCheckout")] = config_answer
    if config_answer == (0, "true\n"):
        answers[("sparse-checkout", "list")] = (0, "a\nb/\n")
    if expected is None:
        with pytest.raises(JjError):
            wire(run).git.sparse_paths(folder)
    else:
        assert wire(run).git.sparse_paths(folder) == expected
    assert calls == [(["/opt/homebrew/bin/git", "config", "--get", "core.sparseCheckout"], folder),
                     *([(["/opt/homebrew/bin/git", "sparse-checkout", "list"], folder)]
                       if config_answer == (0, "true\n") else [])]
