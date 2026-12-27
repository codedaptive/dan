# codechi:test zit
"""Git checkout preserves uncommitted changes when detaching HEAD."""
import pytest

from dan.model.errors import GitError


@pytest.mark.parametrize("target_path, refuses", [
    pytest.param(None, False, id="same-commit"),
    pytest.param("other", False, id="carries"),
    pytest.param("dir/file", True, id="refuses"),
])
def test_detach_keeps_changes(repository, working_file, target_path, refuses):
    g, r = repository.git, repository.repo
    assert g.symbolic_ref(r) == "refs/heads/main"
    main = g.resolve(r)
    target = main
    if target_path is not None:
        g.create_branch(r, "side", "main")
        g.checkout(r, "side")
        repository.write(target_path, b"target content\n")
        g.stage(r)
        target = g.commit(r, "target")
        g.checkout(r, "main")

    repository.write("bytes", b"staged change\n")
    g.stage(r, ("bytes",))
    repository.write("dir/file", b"unstaged change\n")

    if refuses:
        with pytest.raises(GitError):
            g.checkout(r, target, detached=True)
        assert g.symbolic_ref(r) == "refs/heads/main"
        assert g.resolve(r) == main
    else:
        g.checkout(r, target, detached=True)
        assert g.symbolic_ref(r) is None
        assert g.resolve(r) == target

    assert g.resolve(r, "main") == main
    assert g.status(r) == {"bytes": "M ", "dir/file": " M"}
    paths = ("bytes", "dir/file", "other") if target_path == "other" else ("bytes", "dir/file")
    contents = {name: working_file(name) for name in paths}
    assert contents["bytes"] == b"staged change\n"
    assert contents["dir/file"] == b"unstaged change\n"
    if target_path == "other":
        assert contents["other"] == b"target content\n"
