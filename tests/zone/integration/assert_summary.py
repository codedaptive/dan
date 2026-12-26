def _assert_summary(lines, mode):
    if mode in ("parent-pass", "parent-fail", "parent-pass-child-queued", "parent-queued-child-fail"):
        summary = "zone-test: FAIL (exit 1)" if mode in ("parent-fail", "parent-queued-child-fail") else "zone-test: PASS (exit 0)"
        assert summary in lines
        if mode == "parent-pass-child-queued":
            assert lines[-1] == "WAITING: zone-tool job wait 20260101-000000-000001"
        elif mode == "parent-queued-child-fail":
            assert lines[-1] == "WAITING: zone-tool job wait 20260101-000000-000003"
        else:
            assert lines[-1] == summary
    if mode in ("child-submit-fail", "parent-queued-child-submit-fail", "parent-broken-child-submit-fail"):
        assert "zone-test: FAIL (exit 1)" in lines
    if mode == "parent-queued-child-submit-fail":
        assert lines[-1] == "WAITING: zone-tool job wait 20260101-000000-000003"
