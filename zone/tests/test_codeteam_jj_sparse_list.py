import subprocess

import pytest

import codeteam_jj as layer


@pytest.fixture
def sparse_list(load_share):
    return load_share("codeteam_jj_sparse_list.py")


class JjError(Exception):
    pass


class FakeHost:
    def __init__(self, output="", error=None):
        self.output = output
        self.error = error
        self.calls = []

    def history(self):
        return "jj"

    def _jj(self, args, folder, config, run):
        self.calls.append((args, folder, config, run))
        if self.error is not None:
            raise self.error
        return subprocess.CompletedProcess(args, 0, self.output, "")


@pytest.mark.parametrize("explicit_run", [True, False], ids=["explicit-run", "default-run"])
def test_sparse_list_calls_jj_with_exact_arguments(sparse_list, explicit_run):
    sparse_list.host = FakeHost()
    folder, config, run = object(), object(), object()
    if explicit_run:
        sparse_list.sparse_list(folder, config=config, run=run)
    else:
        sparse_list.sparse_list(folder, config=config)
    assert sparse_list.host.calls == [
        (["--ignore-working-copy", "sparse", "list"], folder, config, run if explicit_run else None)
    ]


@pytest.mark.parametrize("output,expected", [
    ("src\n  docs/ \n\n", ("src", "docs")),
    ("", ()),
    ("a//\n", ("a/",)),
], ids=["ordered-trimmed-nonblank", "empty", "one-trailing-slash"])
def test_sparse_list_parses_paths(sparse_list, output, expected):
    sparse_list.host = FakeHost(output)
    assert sparse_list.sparse_list("folder", config="config") == expected


def test_sparse_list_propagates_jj_error_unchanged(sparse_list):
    error = JjError("failed")
    sparse_list.host = FakeHost(error=error)
    with pytest.raises(JjError) as caught:
        sparse_list.sparse_list("folder", config="config")
    assert caught.value is error


@pytest.mark.parametrize("config_answer,expected", [
    pytest.param((0, "true\n"), ("a", "b"), id="sparse"),
    pytest.param((1, ""), (".",), id="unset"),
    pytest.param((0, "false\n"), (".",), id="false"),
    pytest.param((128, ""), None, id="config-error"),
])
def test_sparse_list_ccwuji(ccwuji_case, config_answer, expected):
    folder, config, calls, answers, run = ccwuji_case
    answers[("config", "--get", "core.sparseCheckout")] = config_answer
    if config_answer == (0, "true\n"):
        answers[("sparse-checkout", "list")] = (0, "a\nb/\n")
    if expected is None:
        with pytest.raises(layer.JjError):
            layer.sparse_list(folder, config=config, run=run)
    else:
        assert layer.sparse_list(folder, config=config, run=run) == expected
    assert calls == [(["/opt/homebrew/bin/git", "config", "--get", "core.sparseCheckout"], folder),
                     *([(["/opt/homebrew/bin/git", "sparse-checkout", "list"], folder)]
                       if config_answer == (0, "true\n") else [])]
