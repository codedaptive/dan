# codechi:test zut
import pytest

from dan.timefmt.build_seconds import BuildClock


@pytest.mark.parametrize("lines,end,expected", [
    pytest.param([(1, "    Finished `test` profile [unoptimized + debuginfo] target(s) in 3.5s\n"),
                  (4, "    Finished `dev` profile [unoptimized + debuginfo] target(s) in 1m 02s")],
                 200, 65.5, id="cargo-add"),
    pytest.param([(1, "Finished upload in 2.0s")], 2, 0.0, id="cargo-not-target"),
    pytest.param([(1, "    Finished `test` profile [unoptimized + debuginfo] target(s) in 1h 2m 3s")],
                 2, 3723.0, id="cargo-hours"),
    pytest.param([(1, "    Finished test [unoptimized + debuginfo] target(s) in 3.21s")],
                 2, 3.21, id="cargo-older"),
    pytest.param([(5, "Build complete! (12.34s)\n")], 20, 12.34, id="swiftpm"),
    pytest.param([(1, "----- Captured stdout call -----"), (2, "Build complete! (7.00s)")],
                 20, 0.0, id="captured-pytest-swiftpm"),
    pytest.param([(1, "---- tests::x stdout ----"),
                  (2, "    Finished `test` profile [unoptimized + debuginfo] target(s) in 4.20s")],
                 20, 0.0, id="captured-cargo"),
    pytest.param([(1, "\x1b[32mBuild complete!\x1b[0m (12.34s)")],
                 20, 12.34, id="coloured-swiftpm"),
    pytest.param([(1, "\x1b[1m\x1b[32m    Finished\x1b[0m `test` profile [unoptimized + debuginfo] target(s) in 3.50s")],
                 20, 3.5, id="coloured-cargo"),
    pytest.param([(1, "----- Captured stdout call -----"), (2, "===== short test summary info ====="),
                  (3, "Build complete! (2.00s)")], 20, 2.0, id="pytest-section-closes"),
    pytest.param([(1, "---- tests::x stdout ----"), (2, "test result: FAILED. 0 passed; 1 failed"),
                  (3, "    Finished `test` profile [unoptimized + debuginfo] target(s) in 4.20s")],
                 20, 4.2, id="cargo-section-closes"),
    pytest.param([(1, "E       AssertionError: assert 'Build complete! (3.10s)' in ''")],
                 20, 0.0, id="swiftpm-embedded-marker"),
    pytest.param([(1, "    Build complete! (3.10s)")], 20, 0.0, id="swiftpm-embedded-indent"),
    pytest.param([(1, "error: test failed, log:     Finished `test` profile [unoptimized + debuginfo] target(s) in 4.20s")],
                 20, 0.0, id="cargo-embedded-marker"),
    pytest.param([(1, "            Finished `test` profile [unoptimized + debuginfo] target(s) in 4.20s")],
                 20, 0.0, id="cargo-embedded-indent"),
    pytest.param([(1, "Build complete! (2.50s)"), (2, "    Build complete! (9.00s)")],
                 20, 2.5, id="swiftpm-real-and-embedded"),
    pytest.param([(5, "Command line invocation:\n"), (6, "\n"),
                  (7, "    /usr/bin/xcodebuild -scheme App build-for-testing\n"),
                  (165, "** TEST BUILD SUCCEEDED **\n"), (170, "Command line invocation:"),
                  (171, "    /usr/bin/xcodebuild test-without-building"), (175, "Testing started")],
                 200, 160.0, id="xcode-test-without-building"),
    pytest.param([(2, "Command line invocation:"), (3, "    /usr/bin/xcodebuild test -scheme App"),
                  (50, "Testing started on device")], 100, 48.0, id="xcode-test"),
    pytest.param([(10, "Command line invocation:"), (11, "    xcodebuild build"),
                  (20, "  ** BUILD SUCCEEDED **  \n"), (40, "** BUILD SUCCEEDED **")], 50, 10.0,
                 id="xcode-close-** BUILD SUCCEEDED **"),
    pytest.param([(2, "Command line invocation:"), (3, "    xcodebuild build"),
                  (12, "** BUILD FAILED **"), (20, "Command line invocation:"),
                  (21, "    xcodebuild build-for-testing"), (35, "** TEST BUILD FAILED **")],
                 50, 25.0, id="xcode-multiple"),
    pytest.param([(10, "Command line invocation:"), (11, "    xcodebuild build")],
                 30, 20.0, id="xcode-open"),
    pytest.param([(5, "Command line invocation:"), (6, "  \n"), (7, "    xcodebuild clean"),
                  (8, "    xcodebuild build"), (20, "** BUILD SUCCEEDED **")],
                 30, 0.0, id="xcode-next-nonblank"),
    pytest.param([(1, "================ test session starts ================"),
                  (20, "12 passed in 19.00s\n"), (21, "ordinary output")], 30, 0.0, id="plain-output"),
    pytest.param([], 30, 0.0, id="empty"),
])
def test_seconds(lines, end, expected):
    clock = BuildClock()
    for timestamp, line in lines:
        clock.line(timestamp, line)
    assert clock.seconds(end) == expected


@pytest.mark.parametrize("lines,end,expected", [
    pytest.param([(1.0, "Command line invocation:"), (2.0, "    xcodebuild build-for-testing"),
                  (161.04, "** TEST BUILD SUCCEEDED **")], 200.0, {"build_seconds": 160.0}, id="rounded"),
])
def test_record(lines, end, expected):
    clock = BuildClock()
    for timestamp, line in lines:
        clock.line(timestamp, line)
    assert clock.record(end) == expected
