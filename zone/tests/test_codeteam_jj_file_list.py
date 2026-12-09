import subprocess

import pytest


class JjError(Exception):
    pass


class FakeHost:
    JjError = JjError

    def __init__(self, output, error):
        self.output, self.error = output, error
        self.calls = []

    def _git(self, args, repo, config, run):
        self.calls.append((args, repo, config, run))
        if self.error is not None:
            raise self.error
        return subprocess.CompletedProcess(args, 0, self.output, "")


@pytest.mark.parametrize("filesets,explicit_run,output,expected,argv,error_kind", [
    pytest.param((), True, "z.txt\0\0a b.txt\0café.txt\0", ["z.txt", "a b.txt", "café.txt"],
                 ["ls-tree", "-r", "--name-only", "-z", "rev"], None, id="ccwuji-nul"),
    pytest.param(("glob:*.txt",), False, "", None, None, "filesets", id="ccwuji-filesets-refused"),
    pytest.param((), False, "", None, ["ls-tree", "-r", "--name-only", "-z", "rev"],
                 "process", id="ccwuji-error"),
])
def test_file_list(load_share, filesets, explicit_run, output, expected, argv, error_kind):
    error = JjError("process failed") if error_kind == "process" else None
    host = FakeHost(output, error)
    module = load_share("codeteam_jj_file_list.py", host=host)
    repo, config, run = object(), object(), object()
    kwargs = {"config": config, "filesets": filesets}
    if explicit_run:
        kwargs["run"] = run
    if error_kind:
        with pytest.raises(JjError) as caught:
            module.file_list(repo, "rev", **kwargs)
        if error_kind == "process":
            assert caught.value is error
        else:
            assert "ccwuji" in str(caught.value).lower()
            assert "fileset" in str(caught.value).lower()
    else:
        assert module.file_list(repo, "rev", **kwargs) == expected
    assert host.calls == ([] if argv is None else [(argv, repo, config, run if explicit_run else None)])
