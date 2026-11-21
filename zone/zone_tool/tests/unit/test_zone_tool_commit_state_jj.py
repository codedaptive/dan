import subprocess

from zone_tool.commit_state import commit_state


def test_no_head_is_dirty_without_jj_query(patch_zt, tmp_path):
    def no_head(*args, cwd):
        assert args == ("rev-parse", "--verify", "HEAD^{commit}")
        raise subprocess.CalledProcessError(128, args)

    sparse_calls = []
    patch_zt("git", no_head)
    patch_zt("jj_folder_sparse", lambda root, environ: sparse_calls.append(root) or ("src",))
    assert commit_state(tmp_path) == (None, False)
    assert sparse_calls == []
