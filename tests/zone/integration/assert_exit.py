def _assert_exit(result, wait_exit):
    assert result.returncode == (2 if wait_exit else 0), (result.stdout, result.stderr)
    errors = result.stderr.splitlines()
    if wait_exit:
        assert errors[-1] == f"make: *** [zone-test-one] Error {wait_exit}"
    else:
        assert not any(line.startswith("make: ***") for line in errors)
