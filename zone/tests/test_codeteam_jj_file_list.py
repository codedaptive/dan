import subprocess

import pytest


class JjError(Exception):
    pass


class FakeHost:
    JjError = JjError

    def __init__(self, history, output, error):
        self.kind, self.output, self.error = history, output, error
        self.calls = []

    def history(self):
        return self.kind

    def _jj(self, args, repo, config, run):
        self.calls.append(("jj", args, repo, config, run))
        if self.error is not None:
            raise self.error
        return subprocess.CompletedProcess(args, 0, self.output, "")

    def _git(self, args, repo, config, run):
        self.calls.append(("git", args, repo, config, run))
        if self.error is not None:
            raise self.error
        return subprocess.CompletedProcess(args, 0, self.output, "")


@pytest.mark.parametrize("history,filesets,explicit_run,output,expected,argv,error_kind", [
    pytest.param("jj", (), False, "z.txt\n\na b.txt\n café.txt \n", ["z.txt", "a b.txt", " café.txt "],
                 ["--ignore-working-copy", "file", "list", "-r", "rev"], None, id="jj-default-run"),
    pytest.param("jj", ('root-glob:\"*.txt\"', "other"), True, "b.txt\na.txt\n", ["b.txt", "a.txt"],
                 ["--ignore-working-copy", "file", "list", "-r", "rev", 'root-glob:\"*.txt\"', "other"],
                 None, id="jj-filesets-explicit-run"),
    pytest.param("ccwuji", (), True, "z.txt\0\0a b.txt\0café.txt\0", ["z.txt", "a b.txt", "café.txt"],
                 ["ls-tree", "-r", "--name-only", "-z", "rev"], None, id="ccwuji-nul"),
    pytest.param("ccwuji", ("glob:*.txt",), False, "", None, None, "filesets", id="ccwuji-filesets-refused"),
    pytest.param("jj", (), True, "", None, ["--ignore-working-copy", "file", "list", "-r", "rev"],
                 "process", id="jj-error"),
    pytest.param("ccwuji", (), False, "", None, ["ls-tree", "-r", "--name-only", "-z", "rev"],
                 "process", id="ccwuji-error"),
])
def test_file_list(load_share, history, filesets, explicit_run, output, expected, argv, error_kind):
    error = JjError("process failed") if error_kind == "process" else None
    host = FakeHost(history, output, error)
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
    assert host.calls == ([] if argv is None else [("git" if history == "ccwuji" else "jj", argv, repo, config, run if explicit_run else None)])
