"""The system interpreter bootstrap and syntax-check entry in a disposable git worktree."""
from zone.conftest import write_tree


def test_zone_tool_under_system_path(cli_repo, root, tmp_path):
    repo, env, tool, git = cli_repo
    write_tree(repo, {
        ".gitignore": "__pycache__/\n.pytest_cache/\nscratch/\n",
        "pkg/test_ok.py": "def test_ok():\n    assert True\n",
        "shpkg/tests/a.sh": "#!/bin/bash\nexit 0\n",
        "bad/test_bad.py": "def test_bad():\n    assert False\n",
        "clean/deleted.py": "x = 1\n",
        "mixed/z_deleted.py": "x = 1\n",
        "mixed/bad.py": "def broken(:\n",
    })
    env.update(GIT_CEILING_DIRECTORIES=str(tmp_path), PYTHONDONTWRITEBYTECODE="1", CODETEAM_HOME=str(root))
    git("add", "-A")
    git("commit", "-qm", "entry cases")
    assert git("rev-parse", "--show-toplevel") == str(repo.resolve())
    path = env["PATH"]
    env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin"
    for owns, success, expected, absent in (
        ("pkg:sh*", True, ("ok   pkg", "ok   shpkg/tests/a.sh"), ("test_bad",)),
        ("pkg:ba*", False, ("test_bad",), ()),
        ("pkg:nomatch*", True, (), ()),
        ("pkg/", True, ("ok   pkg",), ()),
    ):
        env["CODETEAM_OWNS"] = owns
        result = tool("test-one", ".")
        output = result.stdout + result.stderr
        assert (result.returncode == 0) == success, output
        assert "Traceback" not in output
        for word in expected:
            assert word in output
        for word in absent:
            assert word not in output

    del env["CODETEAM_OWNS"]
    env.update(PATH=path, ZONE_CHECK_CMD=str(root / "bin/py-syntax-check"))
    (repo / "clean/deleted.py").unlink()
    (repo / "mixed/z_deleted.py").unlink()
    write_tree(repo, {"untracked/bad.py": "def broken(:\n", "scratch/bad.py": "def broken(:\n"})
    for folder, code, verdict in (("clean", 0, ""), ("mixed", 1, "mixed/bad.py"),
                                  ("untracked", 1, "untracked/bad.py"), ("scratch", 0, "")):
        (repo / ".git/codeteam-test-guards.json").unlink(missing_ok=True)
        result = tool("check", folder)
        output = result.stdout + result.stderr
        assert result.returncode == code, output
        assert verdict in output
        assert "Traceback" not in output
