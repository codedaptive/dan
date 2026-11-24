"""The build queue's code: runner/ (bin/codeteam-buildq), watchdog/ (bin/codeteam-watchdog), xcode/
(bin/swift-test-xcode), slot/ (the xcodebuild watch that bin/codeteam-slot execs) and kill_tree.py (the process-tree
kill of runner/ and slot/). Each command in bin/ is a thin entry that puts bin/ on sys.path (and share/, for the
runner, the watchdog and the slot watch, whose code imports share/ modules) and imports its part."""
