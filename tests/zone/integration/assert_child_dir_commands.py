import shlex


def assert_child_dir_commands(submits, scopes, mode):
    custom = {
        "KIT": ["custom-runner", "--dir", "KIT", "DIR=KIT"],
        "KIT/rust": ["custom-runner", "--dir", "KIT/rust", "DIR=KIT/rust"],
        "KIT/rust/schema-migrations": ["custom-runner", "--dir", "KIT/rust/schema-migrations",
                                       "DIR=KIT/rust/schema-migrations"],
    }
    for job, scope in zip(submits, scopes):
        assert job[-3:-1] == ["sh", "-c"]
        tokens = shlex.split(job[-1])
        assert f"DIR={scope}" in tokens
        if mode == "child-dir-custom":
            assert tokens == custom[scope]
        else:
            assert tokens[1:] == ["--no-print-directory", "test-one", f"DIR={scope}"]
