from .assert_child_dir_commands import assert_child_dir_commands


def _assert_submits(submits, scopes, mode, wait, stub):
    assert [job[job.index("--scope") + 1] for job in submits] == scopes
    keys = [job[job.index("--key") + 1] for job in submits]
    assert len(set(keys)) == len(scopes)
    assert all(key.startswith(f"one {scope}") for key, scope in zip(keys, scopes))
    if mode in ("child-dir", "child-dir-custom"):
        assert_child_dir_commands(submits, scopes, mode)
    if mode == "jin":
        assert submits[0][-3:] == ["sh", "-c", f"{stub} test-one KIT"]
    if mode in ("waiting", "mixed", "answered", "parent-waiting", "parent-waiting-children-waiting",
                "parent-pass", "parent-fail", "parent-pass-child-queued", "parent-queued-child-fail",
                "child-submit-fail", "parent-queued-child-submit-fail", "parent-broken-child-submit-fail"):
        assert submits[0][submits[0].index("--wait") + 1] == wait
        assert [job[job.index("--wait") + 1] for job in submits[1:]] == ["1", "1"]
