"""The build queue's code: runner/ (bin/codeteam-buildq), watchdog/ (bin/codeteam-watchdog) and xcode/
(bin/swift-test-xcode). Each command in bin/ is a thin entry that puts bin/ on sys.path (and share/, for the runner and
the watchdog, whose code imports share/ modules) and imports its part."""
