# codechi:test zit
from types import SimpleNamespace

import pytest
from dan.model.errors import JjError
from dan.paths.wuji import GIT


@pytest.mark.parametrize("filesets,explicit_run,output,expected,argv,error_kind", [
    pytest.param((), True, "z.txt\0\0a b.txt\0café.txt\0", ["z.txt", "a b.txt", "café.txt"],
                 ["ls-tree", "-r", "--name-only", "-z", "rev"], None, id="ccwuji-nul"),
    pytest.param(("glob:*.txt",), False, "", None, None, "filesets", id="ccwuji-filesets-refused"),
    pytest.param((), False, "", None, ["ls-tree", "-r", "--name-only", "-z", "rev"],
                 "process", id="ccwuji-error"),
])
def test_file_list(wire, tmp_path, filesets, explicit_run, output, expected, argv, error_kind):
    calls = []

    def git(args, **kwargs):
        calls.append((args, kwargs["cwd"]))
        return SimpleNamespace(returncode=int(error_kind == "process"), stdout=output, stderr="process failed")

    flow = wire(git)
    if error_kind:
        with pytest.raises(JjError) as caught:
            flow.file_list(tmp_path, "rev", filesets=filesets)
        if error_kind == "process":
            assert "process failed" in str(caught.value)
        else:
            assert "ccwuji" in str(caught.value).lower()
            assert "fileset" in str(caught.value).lower()
    else:
        assert flow.file_list(tmp_path, "rev", filesets=filesets) == expected
    assert calls == ([] if argv is None else [([GIT, *argv], str(tmp_path))])


def test_file_list_preserves_git_error(flow, monkeypatch, tmp_path):
    error = JjError("process failed")

    def fail(*args):
        raise error

    monkeypatch.setattr(flow.git, "tree_names", fail)
    with pytest.raises(JjError) as caught:
        flow.file_list(tmp_path, "rev")
    assert caught.value is error


def test_file_list_revision(flow, tmp_path):
    repo = str(tmp_path)
    names = ["a b.txt", "café.txt", "z.md"]
    flow.git.working(repo).files.update({name: b"tracked\n" for name in reversed(names)})
    flow.git.stage(repo)
    flow.git.commit(repo, "base")
    assert flow.file_list(repo, "HEAD") == names
    with pytest.raises(JjError, match="fileset"):
        flow.file_list(repo, "HEAD", filesets=('root-glob:"*.txt"',))
