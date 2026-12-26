def _assert_waiting_lines(lines, mode):
    assert not any(line.startswith("zone-test-exit") for line in lines)
    waiting =[index for index, line in enumerate(lines) if line.startswith("WAITING:")]
    if waiting:
        assert all(line.startswith("WAITING:") for line in lines[waiting[0]:])
    if mode in ("parent-waiting", "parent-waiting-children-waiting"):
        assert lines.count("WAITING: zone-tool job wait 20260101-000000-000003") == 1
